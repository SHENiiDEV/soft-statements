"""Генерация операций через OpenAI Chat Completions (response_format = json_object).

Модель получает период, валюту, начальный баланс, параметры зарплаты, страну и сценарий
пользователя; возвращает JSON со списком операций. Суммы, остатки и итоги модели не
доверяют — их пересчитывает generator.py. При любой ошибке бросается AIError, и app.py
переключается на локальный fallback-генератор.
"""
import json
import os
import re
import ssl
import certifi
import urllib.error
import urllib.request
from datetime import timedelta

from countries import COUNTRIES, CURRENCIES

API_URL = "https://api.openai.com/v1/chat/completions"
DEFAULT_MODEL = "gpt-4o-mini"
TIMEOUT = 60
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

SYSTEM_PROMPT = """You generate synthetic bank transactions for a FICTIONAL bank statement used as a theatre/escape-room prop.

Return ONLY valid JSON of exactly this shape:
{"transactions": [{"date": "YYYY-MM-DD", "time": "HH:MM", "merchant": "...", "category": "...", "description": "...", "amount": -15.40}]}

Hard rules:
1. Every "date" must be inside the given period [date_from, date_to] inclusive and must be a real calendar date.
2. Respect the user's scenario literally: weekdays ("on Wednesdays" means only dates that really fall on a Wednesday in the period; use the calendar provided), time windows (e.g. 16:00-18:00 means every matching time is between 16:00 and 18:00 inclusive), frequency ("every weekday morning", "once a month"), and the character of the spending.
3. "time" is 24-hour "HH:MM".
4. "amount" is a plain JSON number: NEGATIVE for debits (purchases, fees, outgoing transfers), POSITIVE for credits (salary, incoming transfers, refunds). Two decimals. Never zero.
5. Use ONLY invented merchant names. Never use real companies, brands, banks, people or trademarks. Descriptions must be neutral (e.g. "Card payment", "Direct debit", "Salary").
6. If salary / incoming transfer parameters are given, include exactly one such credit per calendar month on the given day (or the closest earlier day if the month is shorter), with the given sender and amount.
7. Keep amounts realistic for the currency and category. Do not add running balances or totals: the server computes them.
8. Do not include any text outside the JSON object."""


class AIError(RuntimeError):
    """OpenAI недоступен или вернул непригодный ответ."""


def api_key():
    return (os.environ.get("OPENAI_API_KEY") or "").strip()


def enabled():
    return bool(api_key())


def model():
    return (os.environ.get("OPENAI_MODEL") or "").strip() or DEFAULT_MODEL


def status():
    return {"enabled": enabled(), "model": model() if enabled() else None,
            "mode": "openai" if enabled() else "fallback"}


def _calendar_hint(date_from, date_to, limit_days=120):
    """Список дат по дням недели, чтобы модель не ошибалась с календарём."""
    days = (date_to - date_from).days + 1
    if days > limit_days:
        return (f"The period is {days} days long. Compute weekdays yourself carefully: "
                f"{date_from.isoformat()} is a {WEEKDAYS[date_from.weekday()]}, "
                f"{date_to.isoformat()} is a {WEEKDAYS[date_to.weekday()]}.")
    buckets = {name: [] for name in WEEKDAYS}
    day = date_from
    while day <= date_to:
        buckets[WEEKDAYS[day.weekday()]].append(day.isoformat())
        day += timedelta(days=1)
    return "Calendar of the period by weekday:\n" + "\n".join(
        f"- {name}: {', '.join(dates) if dates else '(none)'}" for name, dates in buckets.items())


def build_user_prompt(form):
    country = COUNTRIES[form.country]
    lines = [
        f"date_from: {form.date_from.isoformat()}",
        f"date_to: {form.date_to.isoformat()}",
        f"currency: {form.currency} ({CURRENCIES[form.currency]['name']})",
        f"opening_balance: {form.opening_balance}",
        f"country: {form.country} ({country['name']}); merchant names should sound {country['language']}-language and invented",
    ]
    if form.salary_amount > 0:
        lines.append(f"salary / incoming transfer: amount {form.salary_amount} {form.currency}, "
                     f"day of month {form.salary_day}, sender/description: {form.salary_sender}")
    else:
        lines.append("salary / incoming transfer: not specified (add income only if the scenario asks for it)")
    lines.append("")
    lines.append("User scenario (free text, may be in Russian or English):")
    lines.append(form.scenario.strip() or "Ordinary everyday spending of one private person: groceries, "
                                          "transport, cafes, a few online purchases and monthly bills.")
    lines.append("")
    lines.append(_calendar_hint(form.date_from, form.date_to))
    lines.append("")
    lines.append("Generate a realistic number of transactions for the whole period (typically 15-60 per month "
                 "depending on the scenario). Return JSON only.")
    return "\n".join(lines)


def build_messages(form):
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": build_user_prompt(form)}]


def build_payload(form):
    return {
        "model": model(),
        "messages": build_messages(form),
        "response_format": {"type": "json_object"},
        "temperature": 0.7,
    }


def default_transport(payload):
    """POST к OpenAI через urllib. Возвращает распарсенный JSON ответа."""
    request = urllib.request.Request(
        API_URL, data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key()}"},
    )
    try:
        context = ssl.create_default_context()
        context.load_verify_locations(cafile=certifi.where())
        with urllib.request.urlopen(request, timeout=TIMEOUT, context=context) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        detail = ""
        try:
            detail = json.load(error).get("error", {}).get("message", "")
        except Exception:  # noqa: BLE001 — тело ошибки нам не критично
            pass
        detail = detail.replace(api_key(), '[скрыт]') if api_key() else detail
        detail = re.sub(r'sk-[A-Za-z0-9_*-]+', '[скрыт]', detail)
        raise AIError(f"OpenAI вернул HTTP {error.code}. {detail}".strip()) from error
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise AIError(f"Не удалось связаться с OpenAI: {error}") from error


def parse_response(content):
    """Достаёт список операций из текста ответа модели. Бросает AIError при неверной структуре."""
    if isinstance(content, (dict, list)):
        data = content
    else:
        try:
            data = json.loads(str(content))
        except (TypeError, ValueError) as error:
            raise AIError("OpenAI вернул невалидный JSON.") from error
    if isinstance(data, dict):
        items = data.get("transactions")
        if items is None and len(data) == 1:
            (items,) = data.values()
    else:
        items = data
    if not isinstance(items, list):
        raise AIError("В ответе OpenAI нет списка transactions.")
    return items


def generate_transactions(form, transport=None):
    """Сырые операции от модели (ещё не проверенные). Нормализует их generator.normalize_transactions."""
    if not enabled():
        raise AIError("OPENAI_API_KEY не задан.")
    transport = transport or default_transport
    body = transport(build_payload(form))
    try:
        content = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise AIError("Неожиданная структура ответа OpenAI.") from error
    items = parse_response(content)
    if not items:
        raise AIError("OpenAI вернул пустой список операций.")
    return items
