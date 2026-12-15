import json
import random
from datetime import date
from decimal import Decimal
from io import BytesIO

import pytest
from pypdf import PdfReader

import ai
import generator
from app import app
from banks import BANKS, get_bank, list_banks

MARK = "SAMPLE • ОБРАЗЕЦ • PROP"
from countries import COUNTRIES, CURRENCIES
from generator import (FormError, build_fallback_statement, compute_statement, normalize_time,
                       normalize_transactions, parse_form, parse_scenario, validate_transaction)

SCENARIO = ("Клиент катается на такси и ходит в ресторан по средам с 16:00 до 18:00, "
            "покупает кофе по утрам по будням, раз в месяц получает зарплату")


def form(**changes):
    bank = get_bank(changes.get('bank_id','citadele'))
    return {"bank_id": "citadele", "account_holder": "Анна <Примерова>", "holder_address": "Сказочная, 1",
            "country": bank['default_country'] if bank else 'LT', "personal_code": "TEST-CODE-000",
            "currency": "EUR", "date_from": "2026-09-01", "date_to": "2026-11-30",
            "opening_balance": "100", "salary_amount": "1500.50", "salary_day": "31",
            "salary_sender": "Näidis Tarkvara OÜ", "scenario": SCENARIO, "use_ai": False, "seed": 7, **changes}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DEMO_USER", "demo")
    monkeypatch.setenv("DEMO_PASSWORD", "test-pass")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    return app.test_client()


@pytest.fixture
def user(client):
    assert client.post("/login", data={"user": "demo", "password": "test-pass"}).status_code == 302
    return client


# ---------------------------------------------------------------------------
# banks.py
# ---------------------------------------------------------------------------

def test_banks_catalog_is_complete():
    assert len(BANKS) == 12
    assert len({b['id'] for b in BANKS}) == len(BANKS)
    for bank in BANKS:
        assert bank['native'] and bank['layout_style'] == 'native'
        assert bank['default_currency'] in CURRENCIES
        assert bank['default_country'] in COUNTRIES
    assert get_bank('chase')['name'] == 'Chase UK'
    assert get_bank('nope') is None
    list_banks()[0]['name'] = 'changed'
    assert BANKS[0]['name'] == 'Chase UK'


@pytest.mark.parametrize('bank_id', ['fablebank','nordcrest','velvet','amberline','metropay','kestrel','solstice'])
def test_retired_banks_are_unavailable(user, bank_id):
    assert get_bank(bank_id) is None
    assert bank_id not in {b['id'] for b in user.get('/api/banks').json}
    assert user.post('/api/preview',json=form(bank_id=bank_id)).status_code == 400
    assert user.post('/generate',json=form(bank_id=bank_id)).status_code == 400
    assert user.get('/api/iban?bank_id='+bank_id).status_code == 400


# ---------------------------------------------------------------------------
# ai.py: промпт, парсинг JSON, мок-вызов
# ---------------------------------------------------------------------------

def test_ai_disabled_without_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert not ai.enabled()
    assert ai.status()["mode"] == "fallback"
    with pytest.raises(ai.AIError):
        ai.generate_transactions(parse_form(form()))
    monkeypatch.setenv("OPENAI_API_KEY", "   ")
    assert not ai.enabled()


def test_ai_prompt_contains_parameters_and_calendar(monkeypatch):
    monkeypatch.setenv("OPENAI_MODEL", "test-model")
    payload = ai.build_payload(parse_form(form()))
    assert payload["model"] == "test-model" and payload["response_format"] == {"type": "json_object"}
    system, user_msg = payload["messages"]
    assert system["role"] == "system" and "YYYY-MM-DD" in system["content"] and "NEGATIVE" in system["content"]
    text = user_msg["content"]
    for needle in ("2026-09-01", "2026-11-30", "EUR", "100.00", "1500.50", "day of month 31", "Näidis", SCENARIO,
                   "Wednesday: 2026-09-02, 2026-09-09"):
        assert needle in text


def test_ai_parse_response_variants():
    items = [{"date": "2026-09-02", "time": "16:30", "merchant": "X", "category": "Taxi", "description": "", "amount": -5}]
    assert ai.parse_response(json.dumps({"transactions": items})) == items
    assert ai.parse_response({"data": items}) == items
    assert ai.parse_response(items) == items
    for bad in ("not json", json.dumps({"transactions": "nope"}), json.dumps({"a": 1, "b": 2})):
        with pytest.raises(ai.AIError):
            ai.parse_response(bad)


def test_ai_mocked_call_respects_weekdays_and_time_windows(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    f = parse_form(form())
    wednesdays = [d for d in (date(2026, 9, 1).toordinal() + i for i in range(91))
                  if date.fromordinal(d).weekday() == 2]
    generated = [{"date": date.fromordinal(d).isoformat(), "time": f"{16 + i % 2}:{15 + i:02d}", "merchant": f"Taxi Fox {i}",
                  "category": "Taxi", "description": "Card payment", "amount": -12.5 - i} for i, d in enumerate(wednesdays)]
    generated.append({"date": "2026-09-30", "time": "09:00", "merchant": "Näidis Tarkvara OÜ", "category": "Salary",
                      "description": "Salary", "amount": 1500.5})
    seen = {}

    def transport(payload):
        seen["payload"] = payload
        assert payload["response_format"] == {"type": "json_object"}
        return {"choices": [{"message": {"content": json.dumps({"transactions": generated})}}]}

    raw = ai.generate_transactions(f, transport=transport)
    assert "по средам" in seen["payload"]["messages"][1]["content"]
    rows, warnings = normalize_transactions(raw, f.date_from, f.date_to)
    assert not warnings and len(rows) == len(generated)
    taxi = [r for r in rows if r["category"] == "Taxi"]
    assert taxi and all(date.fromisoformat(r["date"]).weekday() == 2 for r in taxi)
    assert all("16:00" <= r["time"] <= "18:00" for r in taxi)
    assert all(isinstance(r["amount"], Decimal) for r in rows)


def test_ai_transport_failure_raises(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")

    def broken(payload):
        return {"choices": []}

    with pytest.raises(ai.AIError):
        ai.generate_transactions(parse_form(form()), transport=broken)


# ---------------------------------------------------------------------------
# generator.py: валидация, Decimal, сортировка, fallback
# ---------------------------------------------------------------------------

def test_validate_transaction_rules():
    start, end = date(2026, 9, 1), date(2026, 9, 30)
    ok = validate_transaction({"date": "2026-09-10", "time": "9:05", "merchant": "A", "amount": "-15.405"}, start, end)
    assert ok["time"] == "09:05" and ok["amount"] == Decimal("-15.41")
    assert validate_transaction({"date": "2026-09-10", "merchant": "A", "amount": 1.005}, start, end)["amount"] == Decimal("1.01")
    for bad in ({"date": "10.09.2026", "merchant": "A", "amount": -1}, {"date": "2026-10-01", "merchant": "A", "amount": -1},
                {"date": "2026-09-31", "merchant": "A", "amount": -1}, {"date": "2026-09-10", "time": "25:00", "merchant": "A", "amount": -1},
                {"date": "2026-09-10", "merchant": "A", "amount": 0}, {"date": "2026-09-10", "merchant": "A", "amount": "abc"},
                {"date": "2026-09-10", "merchant": "", "amount": -1}, "строка"):
        with pytest.raises(ValueError):
            validate_transaction(bad, start, end)
    assert normalize_time("7.5") is None and normalize_time("23:59") == "23:59" and normalize_time("08:15:30") == "08:15"


def test_normalize_sorts_and_reports_dropped_rows():
    start, end = date(2026, 9, 1), date(2026, 9, 30)
    rows, warnings = normalize_transactions([
        {"date": "2026-09-05", "time": "12:00", "merchant": "B", "amount": -2},
        {"date": "2026-09-05", "time": "08:00", "merchant": "A", "amount": -1},
        {"date": "2026-09-01", "time": "23:00", "merchant": "C", "amount": 3},
        {"date": "2026-12-01", "time": "10:00", "merchant": "late", "amount": -1},
    ], start, end)
    assert [r["merchant"] for r in rows] == ["C", "A", "B"]
    assert len(warnings) == 1 and "#4" in warnings[0]


def test_decimal_math_is_exact():
    f = parse_form(form(opening_balance="0.10", salary_amount="0"))
    rows = [{"date": "2026-09-02", "time": "10:00", "merchant": "x", "amount": Decimal("0.10")} for _ in range(10)]
    rows += [{"date": "2026-09-01", "time": "10:00", "merchant": "y", "amount": Decimal("-0.30")}]
    st = compute_statement(f, rows)
    assert st["transactions"][0]["merchant"] == "y" and st["transactions"][0]["balance"] == "-0.20"
    assert st["paid_in"] == "1.00" and st["withdrawn"] == "0.30" and st["closing_balance"] == "0.80"
    balance = Decimal(st["opening_balance"])
    for t in st["transactions"]:
        balance += Decimal(t["amount"])
        assert balance == Decimal(t["balance"])
    assert Decimal(st["opening_balance"]) + Decimal(st["paid_in"]) - Decimal(st["withdrawn"]) == Decimal(st["closing_balance"])


def test_scenario_parser_understands_weekdays_and_time():
    habits = {h.category: h for h in parse_scenario(SCENARIO)}
    assert habits["Taxi"].weekdays == {2} and habits["Restaurant"].weekdays == {2}
    assert habits["Taxi"].window == (16 * 60, 18 * 60 - 1)
    assert habits["Cafe"].weekdays == {0, 1, 2, 3, 4} and habits["Cafe"].window[0] >= 7 * 60
    assert habits["Salary"].income and habits["Salary"].frequency == "monthly"
    english = {h.category: h for h in parse_scenario("Takes a taxi every Friday evening, buys coffee on weekdays")}
    assert english["Taxi"].weekdays == {4} and english["Cafe"].weekdays == {0, 1, 2, 3, 4}


@pytest.mark.parametrize("bank", [b["id"] for b in BANKS])
def test_fallback_statement_follows_scenario_and_balances(bank):
    st = build_fallback_statement(parse_form(form(bank_id=bank,currency=get_bank(bank)["default_currency"])))
    assert st["source"] == "fallback" and st["count"] > 30
    dates = [(t["date"], t["time"]) for t in st["transactions"]]
    assert dates == sorted(dates)
    for t in st["transactions"]:
        assert "2026-09-01" <= t["date"] <= "2026-11-30"
        if t["category"] in ("Taxi", "Restaurant"):
            assert date.fromisoformat(t["date"]).weekday() == 2 and "16:00" <= t["time"] < "18:00"
        if t["category"] == "Cafe":
            assert date.fromisoformat(t["date"]).weekday() < 5 and "07:30" <= t["time"] <= "10:30"
    salaries = [t["date"] for t in st["transactions"] if t["category"] == "Salary"]
    assert salaries == ["2026-09-30", "2026-10-31", "2026-11-30"]
    balance = Decimal(st["opening_balance"])
    for t in st["transactions"]:
        balance += Decimal(t["amount"])
        assert balance == Decimal(t["balance"])
    assert balance == Decimal(st["closing_balance"])


def test_fallback_is_deterministic_for_same_form():
    a = build_fallback_statement(parse_form(form()))
    b = build_fallback_statement(parse_form(form()))
    assert [t["amount"] for t in a["transactions"]] == [t["amount"] for t in b["transactions"]]


def test_fallback_used_when_api_key_missing(user):
    st = user.post("/api/preview", json=form(use_ai=True)).json
    assert st["source"] == "fallback" and any("OPENAI_API_KEY" in w for w in st["warnings"])


def test_fallback_used_when_ai_fails(user, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")

    def boom(form_, transport=None):
        raise ai.AIError("тестовая ошибка")

    monkeypatch.setattr(ai, "generate_transactions", boom)
    st = user.post("/api/preview", json=form(use_ai=True)).json
    assert st["source"] == "fallback" and any("тестовая ошибка" in w for w in st["warnings"])


def test_ai_rows_are_recomputed_by_server(user, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(ai, "generate_transactions", lambda form_, transport=None: [
        {"date": "2026-09-03", "time": "10:00", "merchant": "Fox", "category": "Cafe", "amount": -3.333, "balance": 999999},
        {"date": "2026-09-02", "time": "10:00", "merchant": "Owl", "category": "Cafe", "amount": "-2,50"},
        {"date": "2025-01-01", "time": "10:00", "merchant": "Old", "category": "Cafe", "amount": -1},
    ])
    st = user.post("/api/preview", json=form(use_ai=True)).json
    assert st["source"].startswith("openai:")
    assert [t["merchant"] for t in st["transactions"]] == ["Owl", "Fox"]
    assert st["transactions"][1]["amount"] == "-3.33" and st["transactions"][1]["balance"] == "94.17"
    assert st["withdrawn"] == "5.83" and st["closing_balance"] == "94.17" and len(st["warnings"]) == 1


# ---------------------------------------------------------------------------
# Форма и HTTP
# ---------------------------------------------------------------------------

def test_login_is_required(client):
    assert client.get("/").status_code == 302
    assert client.post("/api/preview", json=form()).status_code == 401
    assert client.post("/generate", json=form()).status_code == 401
    assert client.post("/login", data={"user": "demo", "password": "нет"}).status_code == 401


def test_index_lists_banks_and_status(user):
    html = user.get("/").get_data(as_text=True)
    for bank in BANKS:
        assert bank["name"] in html
    assert "Локальный fallback-генератор" in html and MARK not in html
    assert user.get("/api/status").json["mode"] == "fallback"


def test_demo_iban_endpoint(user):
    body = user.get("/api/iban?country=EE&bank_id=lhv").json
    assert body["iban"].startswith("EE") and "DEMO" in body["iban"] and len(body["iban"]) == 20
    assert generator._mod97(body["iban"][4:] + body["iban"][:4]) == 1
    assert user.get("/api/iban?country=XX").status_code == 400


@pytest.mark.parametrize("changes", [
    {"bank_id": "realbank"}, {"account_holder": " "}, {"opening_balance": "NaN"}, {"salary_amount": "-1"},
    {"salary_day": "32"}, {"date_to": "2026-08-01"}, {"date_to": "2028-01-01"}, {"date_from": "вчера"},
    {"date_from": "2026-02-30"}, {"country": "XX"}, {"currency": "BTC"}, {"iban": "not an iban!"},
    {"scenario": "x" * 5000}, {"seed": "abc"},
])
def test_bad_input(user, changes):
    response = user.post("/api/preview", json={**form(), **changes})
    assert response.status_code == 400 and response.json["error"]
    assert user.post("/api/preview", data="[]", content_type="application/json").status_code == 400


def test_generate_returns_pdf_and_matches_preview(user):
    st = user.post("/api/preview", json=form()).json
    response = user.post("/generate", json={"statement_id": st["id"]})
    assert response.mimetype == "application/pdf" and response.data.startswith(b"%PDF")
    assert "citadele" in response.headers["Content-Disposition"]
    direct = user.post("/generate", json=form(bank_id="wise"))
    assert direct.mimetype == "application/pdf" and direct.headers["X-Statement-Source"] == "fallback"
    assert user.get(f"/api/statements/{direct.headers['X-Statement-Id']}").json["bank"]["id"] == "wise"
    assert user.post("/generate", data=form(bank_id="revolut")).mimetype == "application/pdf"


def test_unknown_statement(user):
    assert user.get("/api/statements/nope.pdf").status_code == 404
    assert user.get("/api/statements/nope").status_code == 404


def test_single_page_native_pdf(user):
    response = user.post('/generate',json=form(date_from='2026-09-01',date_to='2026-09-03',salary_amount='0',scenario=''))
    assert response.status_code == 200
    reader = PdfReader(BytesIO(response.data))
    assert len(reader.pages) == 1
    assert MARK not in reader.pages[0].extract_text()


def test_openai_transport_verifies_tls_and_redacts_key(monkeypatch):
    import urllib.error
    import ssl
    key='sk-test-private-value'
    monkeypatch.setenv('OPENAI_API_KEY',key)
    seen={}
    def fail(request,timeout,context):
        seen['context']=context
        body=BytesIO(json.dumps({'error':{'message':'Incorrect API key provided: '+key}}).encode())
        raise urllib.error.HTTPError(ai.API_URL,401,'Unauthorized',{},body)
    monkeypatch.setattr(ai.urllib.request,'urlopen',fail)
    with pytest.raises(ai.AIError) as error:ai.default_transport({})
    assert key not in str(error.value) and '[скрыт]' in str(error.value)
    assert seen['context'].verify_mode==ssl.CERT_REQUIRED and seen['context'].check_hostname
