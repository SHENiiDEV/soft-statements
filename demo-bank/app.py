"""Общий сервис тестовых выписок: исходные банковские шаблоны.

Операции создаются OpenAI или локально, исходные проекты подключены изолированными
адаптерами.
"""
import hmac
import json
import uuid
import os
import random
import secrets
from functools import wraps
from io import BytesIO
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template, request, send_file, session, url_for


def load_env(path=Path(__file__).parent / ".env"):
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and not key.lstrip().startswith("#"):
                os.environ.setdefault(key.strip(), value.strip().strip('"\''))


load_env()

import ai  # noqa: E402
from banks import default_bank, get_bank, list_banks  # noqa: E402
from countries import COUNTRIES, CURRENCIES  # noqa: E402
from generator import (FormError, build_fallback_statement, compute_statement, generate_iban,  # noqa: E402
                       normalize_transactions, parse_form)
from pdf import render  # noqa: E402
from native_banks import NATIVE_IDS, samples, sample_path
from native_render import NativeError, render_native
from pdf_preview import preview_response

PRODUCTION = os.environ.get('APP_ENV','development').lower() == 'production'
if PRODUCTION:
    missing = [key for key in ('DEMO_USER','DEMO_PASSWORD','SECRET_KEY') if not os.environ.get(key,'').strip()]
    if missing:
        raise RuntimeError('Заполните переменные окружения: '+', '.join(missing))
    if os.environ['DEMO_PASSWORD'] == 'fable-demo':
        raise RuntimeError('Для сервера задайте свой DEMO_PASSWORD в .env.')
    if len(os.environ['SECRET_KEY']) < 32:
        raise RuntimeError('SECRET_KEY должен содержать не меньше 32 символов.')

app = Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
                  SESSION_COOKIE_SAMESITE="Lax", SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
                  MAX_CONTENT_LENGTH=2 * 1024 * 1024)

# Trust exactly one proxy only when explicitly enabled. The published port is loopback-only.
if os.environ.get('TRUST_PROXY','0') == '1':
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app,x_for=1,x_proto=1,x_host=0,x_port=0,x_prefix=0)

# Shared across workers; each authenticated browser has its own document workspace.
from statement_store import StatementStore, workspace_id
STATEMENTS = StatementStore(os.environ.get('STATEMENTS_DB') or Path(__file__).parent/'data'/'statements.sqlite3')

SCENARIO_PRESETS = [
    {"title": "Такси, рестораны по средам, кофе по будням",
     "text": "Клиент катается на такси и ходит в ресторан по средам с 16:00 до 18:00, покупает кофе по утрам "
             "по будням, раз в месяц получает зарплату."},
    {"title": "Фрилансер: подписки, коворкинг, доставка еды",
     "text": "Фрилансер оплачивает коворкинг каждый понедельник утром, заказывает доставку еды по вечерам "
             "в пятницу и субботу с 19:00 до 21:00, платит за 3–4 подписки в начале месяца, два раза в месяц "
             "получает переводы от заказчиков."},
    {"title": "Семья: продукты по выходным, заправка, аптека",
     "text": "Семья закупает продукты по субботам с 10:00 до 13:00, заправляет машину раз в неделю, "
             "раз в месяц платит за коммунальные услуги и интернет, иногда заходит в аптеку, по воскресеньям "
             "ходит в кино."},
]


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("user"):
            return view(*args, **kwargs)
        if request.path.startswith("/api/") or request.path == "/generate":
            return jsonify(error="Сессия закончилась. Войдите снова."), 401
        return redirect(url_for("login"))
    return wrapped


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        user = os.environ.get("DEMO_USER") or "demo"
        password = os.environ.get("DEMO_PASSWORD") or "fable-demo"
        ok_user = hmac.compare_digest(request.form.get("user", "").encode(), user.encode())
        ok_password = hmac.compare_digest(request.form.get("password", "").encode(), password.encode())
        if ok_user and ok_password:
            session.clear()
            session["user"] = user
            workspace_id()
            return redirect(url_for("index"))
        error = "Неверный логин или пароль."
    return render_template("login.html", error=error), 401 if error else 200


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


def _public_banks():
    keys = ("id", "name", "tagline", "legal_entity", "license_number", "bank_address", "bic", "palette",
            "layout_style", "layout_label", "default_currency", "default_country", "statement_title",
            "supported_countries", "variants")
    return [{**{k: bank[k] for k in keys}, "native": bank.get("native", False),
             "supported_currencies": ["GBP"] if bank["id"] in {"halifax", "hsbc", "lloyds", "natwest", "starling"} else list(CURRENCIES)}
            for bank in list_banks()]


@app.get("/")
@login_required
def index():
    countries = {code: {"name": c["name"], "currency": c["currency"], "employers": c["employers"]}
                 for code, c in COUNTRIES.items()}
    currencies = {code: {"name": c["name"], "symbol": c["symbol"]} for code, c in CURRENCIES.items()}
    return render_template("index.html", banks=_public_banks(), countries=countries, currencies=currencies,
                           presets=SCENARIO_PRESETS, ai_status=ai.status())


@app.get('/healthz')
def health():
    with STATEMENTS.connection() as db:db.execute('SELECT 1')
    return jsonify(status='ok')


@app.get("/api/status")
@login_required
def api_status():
    return jsonify(ai.status())


@app.get("/api/banks")
@login_required
def api_banks():
    return jsonify(_public_banks())


@app.get("/api/iban")
@login_required
def api_iban():
    bank_id = request.args.get("bank_id")
    bank = get_bank(bank_id) if bank_id else default_bank()
    if not bank:
        return jsonify(error="Выберите банк из списка."), 400
    country = (request.args.get('country') or bank['default_country']).upper()
    if country not in bank['supported_countries']:
        return jsonify(error='Для выбранного банка нет шаблона этой страны.'),400
    iban = generate_iban(country, bank, random.Random())
    return jsonify(iban=iban, pretty=" ".join(iban[i:i + 4] for i in range(0, len(iban), 4)))


def build_statement(form):
    """ИИ, если включён и запрошен; иначе (или при ошибке) локальный fallback."""
    warnings = []
    if form.use_ai and ai.enabled():
        try:
            raw = ai.generate_transactions(form)
            rows, norm_warnings = normalize_transactions(raw, form.date_from, form.date_to)
            if rows:
                return compute_statement(form, rows, source=f"openai:{ai.model()}", warnings=norm_warnings)
            warnings.append("OpenAI не вернул ни одной валидной операции — использован локальный генератор.")
        except ai.AIError as error:
            warnings.append(f"{error} Использован локальный генератор.")
    elif form.use_ai:
        warnings.append("OPENAI_API_KEY не задан — операции придумал локальный генератор.")
    return build_fallback_statement(form, warnings=warnings)


def _remember(statement):
    STATEMENTS[statement["id"]] = statement
    return statement


def _request_data():
    data = request.get_json(silent=True)
    if data is None:
        data = request.form.to_dict(flat=True)
        if "use_ai" in data:
            data["use_ai"] = data["use_ai"] not in ("", "0", "false", "off")
    return data


def _pdf_response(statement):
    bank = get_bank(statement["bank"]["id"])
    filename = f"{bank['id']}-{statement['date_from']}_{statement['date_to']}.pdf"
    data = statement.get("_pdf")
    if data is None:
        data = render_native(statement) if bank.get("native") else render(statement, bank)
        statement["_pdf"] = data
        STATEMENTS[statement["id"]] = statement
    return send_file(BytesIO(data), mimetype="application/pdf", as_attachment=request.args.get("inline") != "1",
                     download_name=filename)


@app.post("/api/preview")
@login_required
def api_preview():
    try:
        form = parse_form(_request_data())
    except FormError as error:
        return jsonify(error=str(error)), 400
    statement = _remember(build_statement(form))
    return jsonify({k: v for k, v in statement.items() if not k.startswith("_")}), 201


@app.post("/generate")
@login_required
def generate():
    data = _request_data()
    statement_id = (data or {}).get("statement_id")
    if statement_id and statement_id in STATEMENTS:
        return _pdf_response(STATEMENTS[statement_id])
    try:
        form = parse_form(data)
    except FormError as error:
        return jsonify(error=str(error)), 400
    statement = _remember(build_statement(form))
    response = _pdf_response(statement)
    response.headers["X-Statement-Id"] = statement["id"]
    response.headers["X-Statement-Source"] = statement["source"]
    return response


@app.get("/api/statements/<statement_id>")
@login_required
def statement_json(statement_id):
    statement = STATEMENTS.get(statement_id)
    if not statement:
        return jsonify(error="Выписка не найдена. Создайте её заново."), 404
    return jsonify({k: v for k, v in statement.items() if not k.startswith("_")})


@app.get('/api/statements/<statement_id>/data')
@login_required
def statement_data(statement_id):
    from native_adapter import native_data
    statement = STATEMENTS.get(statement_id)
    if not statement:
        return jsonify(error='Выписка не найдена.'),404
    if statement.get('pdf_edited'):
        return jsonify(error='Текстовые правки PDF не изменяют исходный JSON. Скачайте данные исходной выписки.'),400
    raw = statement.get('_native_data') or native_data(statement)
    if request.args.get('download') == '1':
        data = json.dumps(raw,ensure_ascii=False,indent=2).encode('utf-8')
        return send_file(BytesIO(data),mimetype='application/json',as_attachment=True,
                         download_name=f"{statement['bank']['id']}-data.json")
    return jsonify(raw)


@app.get("/api/statements/<statement_id>.pdf")
@login_required
def statement_pdf(statement_id):
    statement = STATEMENTS.get(statement_id)
    if not statement:
        return jsonify(error="Выписка не найдена. Создайте её заново."), 404
    return _pdf_response(statement)


@app.errorhandler(NativeError)
def native_error(error):
    return jsonify(error=str(error)), 422


@app.get("/api/banks/<bank_id>/samples")
@login_required
def bank_samples(bank_id):
    country = request.args.get('country')
    if country and (not get_bank(bank_id) or country not in get_bank(bank_id)['supported_countries']):
        return jsonify(error='Для выбранного банка нет шаблона этой страны.'),400
    if bank_id not in NATIVE_IDS:
        return jsonify(error="У банка нет исходных примеров."), 404
    return jsonify(samples(bank_id,country))


def _wise_legacy_metadata():
    from native_banks import ROOT
    path=Path(os.environ.get('PRIVATE_SAMPLES_DIR') or ROOT/'private-samples')/'wise'/'metadata.json'
    if path.exists():return json.loads(path.read_text(encoding='utf-8'))
    return {'currency':'GBP','period_start':'1 February 2025','period_end':'5 May 2025',
            'generated_on':'5 May 2025','account_holder':{'name':'Test Example','address_lines':['1 Example Street','Test City']},
            'account_details':{'currency':'GBP','account_number':'00000000','sort_code':'00-00-00'}}


@app.get("/api/banks/<bank_id>/samples/<sample_id>")
@login_required
def bank_sample(bank_id, sample_id):
    try:
        path = sample_path(bank_id, sample_id)
    except ValueError as error:
        return jsonify(error=str(error)), 404
    if path.suffix.lower() == '.pdf':
        if request.args.get('info') == '1':
            return preview_response(path.read_bytes())
        statement = {"bank": get_bank(bank_id), "_sample_pdf": path.read_bytes()}
        return send_file(BytesIO(render_native(statement)), mimetype="application/pdf")
    raw = json.loads(path.read_text(encoding='utf-8'))
    if bank_id == 'wise' and isinstance(raw, list):
        # The original Wise fixtures store pages rather than a complete statement.
        raw = {"metadata": _wise_legacy_metadata(),
               "transactions": [{**tx, "date": (tx.get("sub_items") or [""])[0],
                                 "outgoing": str(tx.get("outgoing") or "").replace("-", "")} for page in raw for tx in page]}
    return jsonify(raw)


@app.get('/api/banks/<bank_id>/samples/<sample_id>/pages/<int:page_number>.png')
@login_required
def sample_page(bank_id, sample_id, page_number):
    try:
        path = sample_path(bank_id, sample_id)
        if path.suffix.lower() != '.pdf':
            raise ValueError('Выберите PDF-пример.')
    except ValueError as error:
        return jsonify(error=str(error)), 404
    return preview_response(render_native({'bank':get_bank(bank_id),'_sample_pdf':path.read_bytes()}),page_number)


@app.get('/api/statements/<statement_id>/pages/<int:page_number>.png')
@login_required
def statement_page(statement_id, page_number):
    statement = STATEMENTS.get(statement_id)
    if not statement or not statement.get('_pdf'):
        return jsonify(error='Выписка не найдена.'), 404
    return preview_response(statement['_pdf'],page_number)


@app.post("/api/native/preview")
@login_required
def native_preview():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or data.get("bank_id") not in NATIVE_IDS:
        return jsonify(error="Выберите исходный банк."), 400
    raw = data.get("data")
    if not isinstance(raw, dict) or not isinstance(raw.get("transactions"), list):
        return jsonify(error="Нужен JSON-объект со списком transactions."), 400
    if len(raw['transactions']) > 2000:
        return jsonify(error="Не больше 2000 операций."), 400
    statement = {"id": uuid.uuid4().hex, "bank": get_bank(data['bank_id']),
                 "date_from": "sample", "date_to": "sample", "_native_data": raw}
    # Render before remembering: an invalid example never becomes a broken download.
    statement['_pdf'] = render_native(statement)
    _remember(statement)
    from pypdf import PdfReader
    return jsonify(id=statement['id'], pages=len(PdfReader(BytesIO(statement['_pdf'])).pages),
                   pdf_url=f"/api/statements/{statement['id']}.pdf"), 201


from document_editor import register_editor
register_editor(app, login_required, STATEMENTS, _remember)


from data_editor import register_data_editor
register_data_editor(app,login_required,STATEMENTS,_remember)

from catalog_routes import register_catalog
register_catalog(app,login_required,_remember)

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT") or 5050))
