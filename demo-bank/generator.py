"""Проверка формы, нормализация операций, финансовая математика и fallback-генератор.

Все суммы — Decimal с округлением до цента (ROUND_HALF_UP). Вычислениям ИИ здесь не
доверяют: остаток, приход, расход и конечный баланс всегда пересчитываются построчно.
"""
import hashlib
import random
import re
import uuid
from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from banks import get_bank
from countries import CATEGORIES, COUNTRIES, CURRENCIES

CENT = Decimal("0.01")
ZERO = Decimal("0.00")
MAX_AMOUNT = Decimal("1000000")
MAX_DAYS = 366
MAX_TRANSACTIONS = 2000
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_RE = re.compile(r"^(\d{1,2})[:.hH](\d{2})(?::\d{2})?$")
IBAN_RE = re.compile(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}$")


class FormError(ValueError):
    """Ошибка ввода: текст показывается пользователю."""


@dataclass
class Form:
    bank_id: str
    account_holder: str
    holder_address: str
    iban: str
    country: str
    currency: str
    date_from: date
    date_to: date
    opening_balance: Decimal
    salary_amount: Decimal = ZERO
    salary_day: int = 25
    salary_sender: str = ""
    scenario: str = ""
    use_ai: bool = True
    seed: int | None = None
    bank_fields: dict = field(default_factory=dict)

    @property
    def days(self):
        return (self.date_to - self.date_from).days + 1


# ---------------------------------------------------------------------------
# Разбор формы
# ---------------------------------------------------------------------------

def _text(data, key, label, limit, required=True):
    value = " ".join(str(data.get(key) or "").split())
    if not value and required:
        raise FormError(f"Заполните поле «{label}».")
    if len(value) > limit:
        raise FormError(f"«{label}»: не больше {limit} символов.")
    return value


def to_decimal(value, places=CENT):
    """Приводит число/строку к Decimal с округлением ROUND_HALF_UP. Бросает InvalidOperation."""
    if isinstance(value, bool):
        raise InvalidOperation("bool is not a number")
    if isinstance(value, float):
        value = repr(value)
    text = str(value).strip().replace("−", "-").replace(" ", "").replace("\xa0", "")
    if "," in text and "." not in text:
        text = text.replace(",", ".")
    else:
        text = text.replace(",", "")
    result = Decimal(text)
    if not result.is_finite():
        raise InvalidOperation("non-finite")
    return result.quantize(places, rounding=ROUND_HALF_UP)


def _money(data, key, label, allow_negative=False, default=None):
    raw = data.get(key)
    if (raw is None or str(raw).strip() == "") and default is not None:
        return default
    try:
        value = to_decimal(raw if raw is not None else "0")
    except (InvalidOperation, ValueError, TypeError):
        raise FormError(f"«{label}»: укажите число.") from None
    low = -MAX_AMOUNT if allow_negative else ZERO
    if not low <= value <= MAX_AMOUNT:
        raise FormError(f"«{label}»: сумма должна быть от {low} до {MAX_AMOUNT}.")
    return value


def _int(data, key, label, low, high, default=None):
    raw = data.get(key)
    if (raw is None or str(raw).strip() == "") and default is not None:
        return default
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError):
        raise FormError(f"«{label}»: целое число от {low} до {high}.") from None
    if not low <= value <= high:
        raise FormError(f"«{label}»: целое число от {low} до {high}.")
    return value


def _date(data, key, label):
    raw = str(data.get(key) or "").strip()
    if not DATE_RE.match(raw):
        raise FormError(f"Укажите дату в поле «{label}» в формате ГГГГ-ММ-ДД.")
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise FormError(f"«{label}»: такой даты не существует.") from None


def normalize_iban(value):
    """Убирает пробелы, приводит к верхнему регистру. Пустая строка — IBAN не задан."""
    return re.sub(r"\s+", "", str(value or "")).upper()


def format_iban(value):
    clean = normalize_iban(value)
    return " ".join(clean[i:i + 4] for i in range(0, len(clean), 4))


def parse_form(data):
    if not isinstance(data, dict):
        raise FormError("Неверный формат запроса.")
    bank = get_bank(data.get("bank_id") or data.get("bank"))
    if not bank:
        raise FormError("Выберите банк из списка.")
    country = str(data.get("country") or bank["default_country"]).strip().upper()
    if country not in COUNTRIES:
        raise FormError("Выберите страну из списка.")
    if country not in bank['supported_countries']:
        raise FormError('Для выбранного банка нет шаблона этой страны.')
    bank_fields = {spec['key']: _text(data, spec['key'], spec['label'], spec['max_length'], spec['required'])
                   for spec in bank['variants'][country]['fields']}
    currency = str(data.get("currency") or bank["default_currency"]).strip().upper()
    if currency not in CURRENCIES:
        raise FormError("Выберите валюту из списка.")
    if bank['id'] in {'halifax', 'hsbc', 'lloyds', 'natwest', 'starling'} and currency != 'GBP':
        raise FormError('Исходный шаблон этого банка поддерживает только GBP.')
    date_from, date_to = _date(data, "date_from", "Дата с"), _date(data, "date_to", "Дата по")
    if date_to < date_from:
        raise FormError("Дата «по» раньше даты «с».")
    if (date_to - date_from).days >= MAX_DAYS:
        raise FormError("Период не может быть длиннее года.")
    iban = normalize_iban(data.get("iban"))
    if iban and not IBAN_RE.match(iban):
        raise FormError("IBAN: 15–34 латинских букв и цифр, начиная с кода страны (или оставьте пустым).")
    if iban and not iban.startswith(country):
        raise FormError('Код страны в IBAN должен совпадать с выбранной страной шаблона.')
    if not iban:
        iban = generate_iban(country, bank)
    salary_amount = _money(data, "salary_amount", "Зарплата", default=ZERO)
    salary_sender = _text(data, "salary_sender", "Отправитель зарплаты", 80, required=False)
    if salary_amount and not salary_sender:
        salary_sender = COUNTRIES[country]["employers"][0]
    seed = data.get("seed")
    try:
        seed = int(seed) if seed not in (None, "") else None
    except (TypeError, ValueError):
        raise FormError("«seed»: целое число.") from None
    use_ai = data.get("use_ai")
    return Form(
        bank_id=bank["id"],
        account_holder=_text(data, "account_holder", "ФИО владельца", 80),
        holder_address=_text(data, "holder_address", "Адрес владельца", 200),
        iban=iban, country=country, currency=currency,
        date_from=date_from, date_to=date_to,
        opening_balance=_money(data, "opening_balance", "Начальный баланс", allow_negative=True),
        salary_amount=salary_amount,
        salary_day=_int(data, "salary_day", "День зарплаты", 1, 31, default=25),
        salary_sender=salary_sender,
        scenario=_text(data, "scenario", "Сценарий транзакций", 4000, required=False),
        use_ai=True if use_ai is None else bool(use_ai),
        seed=seed,
        bank_fields=bank_fields,
    )


# ---------------------------------------------------------------------------
# Демо-IBAN
# ---------------------------------------------------------------------------

def _mod97(text):
    total = 0
    for ch in text:
        total = (total * (100 if ch.isalpha() else 10) + (ord(ch) - 55 if ch.isalpha() else int(ch))) % 97
    return total


def generate_iban(country, bank=None, rng=None):
    """IBAN-подобный номер с вымышленным банковским кодом; контрольные цифры рассчитаны по mod-97."""
    rng = rng or random.Random()
    country = country if country in COUNTRIES else "GB"
    bank_code = (bank or {}).get("iban_bank_code") or "DEMO"
    length = COUNTRIES[country]["iban_length"]
    digits = "".join(str(rng.randrange(10)) for _ in range(max(6, length - 4 - len(bank_code))))
    bban = bank_code + digits
    check = 98 - _mod97(bban + country + "00")
    return f"{country}{check:02d}{bban}"


# ---------------------------------------------------------------------------
# Нормализация операций (ответ ИИ или fallback)
# ---------------------------------------------------------------------------

def normalize_time(value):
    """Приводит время к «HH:MM». Возвращает None, если распознать нельзя."""
    text = str(value if value is not None else "").strip()
    match = TIME_RE.match(text)
    if not match:
        return None
    hour, minute = int(match.group(1)), int(match.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return f"{hour:02d}:{minute:02d}"


def validate_transaction(item, date_from, date_to):
    """Строгая проверка одной операции. Возвращает нормализованный словарь или бросает ValueError."""
    if not isinstance(item, dict):
        raise ValueError("операция должна быть объектом")
    raw_date = str(item.get("date") or "").strip()
    if not DATE_RE.match(raw_date):
        raise ValueError(f"дата «{raw_date}» не в формате YYYY-MM-DD")
    try:
        day = date.fromisoformat(raw_date)
    except ValueError:
        raise ValueError(f"даты «{raw_date}» не существует") from None
    if not date_from <= day <= date_to:
        raise ValueError(f"дата {raw_date} вне периода {date_from}–{date_to}")
    time_value = normalize_time(item.get("time") if item.get("time") not in (None, "") else "12:00")
    if time_value is None:
        raise ValueError(f"время «{item.get('time')}» не в формате HH:MM")
    try:
        amount = to_decimal(item.get("amount"))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(f"сумма «{item.get('amount')}» не число") from None
    if amount == 0 or abs(amount) > MAX_AMOUNT:
        raise ValueError(f"сумма {amount} вне допустимого диапазона")
    merchant = " ".join(str(item.get("merchant") or item.get("description") or "").split())[:80]
    if not merchant:
        raise ValueError("пустое название продавца")
    description = " ".join(str(item.get("description") or "").split())[:160]
    category = " ".join(str(item.get("category") or "Other").split())[:40]
    return {"date": raw_date, "time": time_value, "merchant": merchant, "category": category,
            "description": description, "amount": amount}


def normalize_transactions(items, date_from, date_to):
    """Отбрасывает невалидные операции, сортирует по (date, time). Возвращает (rows, warnings)."""
    rows, warnings = [], []
    if not isinstance(items, list):
        return rows, ["Список операций отсутствует или имеет неверный формат."]
    for index, item in enumerate(items[:MAX_TRANSACTIONS]):
        try:
            rows.append(validate_transaction(item, date_from, date_to))
        except ValueError as error:
            warnings.append(f"Операция #{index + 1} пропущена: {error}.")
    if len(items) > MAX_TRANSACTIONS:
        warnings.append(f"Учтены только первые {MAX_TRANSACTIONS} операций.")
    rows.sort(key=lambda row: (row["date"], row["time"]))
    return rows, warnings


# ---------------------------------------------------------------------------
# Финансовая математика
# ---------------------------------------------------------------------------

def compute_statement(form, transactions, source="fallback", warnings=None, rng=None):
    """Пересчитывает running balance и итоги через Decimal; возвращает JSON-совместимый словарь."""
    rng = rng or random.Random(form_seed(form))
    bank = get_bank(form.bank_id)
    rows = sorted(transactions, key=lambda row: (row["date"], row["time"]))
    balance = form.opening_balance.quantize(CENT)
    paid_in = withdrawn = ZERO
    out = []
    for index, row in enumerate(rows, start=1):
        amount = to_decimal(row["amount"])
        balance = (balance + amount).quantize(CENT)
        if amount > 0:
            paid_in += amount
        else:
            withdrawn -= amount
        out.append({
            "seq": index, "date": row["date"], "time": row["time"], "merchant": row["merchant"],
            "category": row.get("category") or "Other", "description": row.get("description") or "",
            "amount": f"{amount:.2f}", "balance": f"{balance:.2f}",
        })
    closing = (form.opening_balance + paid_in - withdrawn).quantize(CENT)
    assert closing == balance, "итог расходится с построчным остатком"
    country = COUNTRIES[form.country]
    return {
        "id": uuid.uuid4().hex,
        "statement_number": f"{form.date_to.year}-{rng.randrange(100000, 999999)}",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "bank": {k: bank[k] for k in ("id", "name", "tagline", "legal_entity", "license_number",
                                        "bank_address", "bic", "palette", "layout_style", "statement_title")},
        "account_holder": form.account_holder, "holder_address": form.holder_address,
        "bank_fields": dict(form.bank_fields),
        "iban": form.iban, "iban_pretty": format_iban(form.iban), "bic": bank["bic"],
        "country": form.country, "country_name": country["name"],
        "currency": form.currency, "symbol": CURRENCIES[form.currency]["symbol"],
        "date_from": form.date_from.isoformat(), "date_to": form.date_to.isoformat(),
        "opening_balance": f"{form.opening_balance:.2f}", "paid_in": f"{paid_in:.2f}",
        "withdrawn": f"{withdrawn:.2f}", "closing_balance": f"{closing:.2f}",
        "count": len(out), "transactions": out,
        "source": source, "warnings": list(warnings or []),
        "scenario": form.scenario,
    }


# ---------------------------------------------------------------------------
# Fallback-генератор: разбирает свободный сценарий простыми правилами
# ---------------------------------------------------------------------------

WEEKDAY_STEMS = {
    0: ("понедельн", "пн", "monday", "mon"), 1: ("вторн", "вт", "tuesday", "tue"),
    2: ("сред", "ср", "wednesday", "wed"), 3: ("четверг", "чт", "thursday", "thu"),
    4: ("пятниц", "пт", "friday", "fri"), 5: ("суббот", "сб", "saturday", "sat"),
    6: ("воскрес", "вс", "sunday", "sun"),
}
CATEGORY_KEYWORDS = (
    ("Taxi", ("такси", "taxi", "cab", "ride")),
    ("Restaurant", ("ресторан", "restaurant", "ужин", "обед", "dinner", "lunch", "пицц", "суши", "бистро")),
    ("Cafe", ("кофе", "coffee", "кафе", "cafe", "café", "латте", "капучино", "пекарн", "bakery")),
    ("Groceries", ("продукт", "grocer", "супермаркет", "supermarket", "магазин", "еду", "food")),
    ("Transport", ("метро", "автобус", "транспорт", "проезд", "bus", "metro", "train", "поезд", "трамва")),
    ("Fuel", ("бензин", "заправ", "fuel", "petrol", "gas station", "топлив")),
    ("Pharmacy", ("аптек", "pharmacy", "лекарств")),
    ("Health", ("врач", "клиник", "doctor", "clinic", "спортзал", "фитнес", "gym", "dentist", "стоматолог")),
    ("Entertainment", ("кино", "cinema", "концерт", "concert", "бар", "bar", "театр", "theatre", "игр", "game")),
    ("Subscription", ("подписк", "subscription", "стриминг", "streaming", "музык", "music")),
    ("Shopping", ("одежд", "покупк", "shopping", "clothes", "обув", "техник", "electronics", "книг", "books")),
    ("Utilities", ("коммунал", "электр", "utilities", "electricity", "аренд", "rent", "вода", "water", "газ")),
    ("Telecom", ("связь", "мобильн", "телефон", "phone", "интернет", "internet")),
)
INCOME_KEYWORDS = ("зарплат", "salary", "оклад", "получает", "payroll", "wage", "доход", "поступлен", "перевод от")
AMOUNT_RANGES = {
    "Taxi": (7, 28), "Restaurant": (18, 75), "Cafe": (2.5, 7.5), "Groceries": (8, 90), "Transport": (2, 12),
    "Fuel": (30, 85), "Pharmacy": (4, 35), "Health": (20, 90), "Entertainment": (9, 40),
    "Subscription": (5, 16), "Shopping": (12, 120), "Utilities": (45, 140), "Telecom": (10, 40),
}
DEFAULT_WINDOWS = {
    "Taxi": (8 * 60, 23 * 60), "Restaurant": (12 * 60, 21 * 60 + 30), "Cafe": (7 * 60 + 30, 11 * 60),
    "Groceries": (10 * 60, 20 * 60 + 30), "Transport": (7 * 60, 19 * 60), "Fuel": (7 * 60, 20 * 60),
    "Pharmacy": (9 * 60, 20 * 60), "Health": (8 * 60, 18 * 60), "Entertainment": (17 * 60, 23 * 60),
    "Subscription": (0, 8 * 60), "Shopping": (10 * 60, 20 * 60), "Utilities": (6 * 60, 10 * 60),
    "Telecom": (6 * 60, 10 * 60), "Salary": (8 * 60, 10 * 60), "Transfer": (9 * 60, 18 * 60),
}
TIME_IN_TEXT = re.compile(r"(\d{1,2})[:.](\d{2})")
HOUR_RANGE = re.compile(r"(?:с|from|between)\s*(\d{1,2})\s*(?:до|to|and|[-–])\s*(\d{1,2})\s*(?:час|ч\b|h\b|o'clock|$)")


@dataclass
class Habit:
    category: str
    weekdays: set = field(default_factory=lambda: set(range(7)))
    window: tuple = (9 * 60, 20 * 60)
    frequency: str = "each"      # each | weekly | monthly | per_week:N
    per_week: int = 2
    income: bool = False
    label: str = ""


def _parse_window(clause):
    times = TIME_IN_TEXT.findall(clause)
    if len(times) >= 2:
        start = int(times[0][0]) * 60 + int(times[0][1])
        end = int(times[1][0]) * 60 + int(times[1][1])
        if start < end <= 24 * 60:
            return start, end - 1
    if len(times) == 1:
        start = int(times[0][0]) * 60 + int(times[0][1])
        return max(0, start - 20), min(24 * 60 - 1, start + 40)
    hours = HOUR_RANGE.search(clause)
    if hours:
        start, end = int(hours.group(1)) * 60, int(hours.group(2)) * 60
        if start < end <= 24 * 60:
            return start, end - 1
    if any(word in clause for word in ("утр", "morning", "breakfast", "завтрак")):
        return 7 * 60 + 30, 10 * 60 + 30
    if any(word in clause for word in ("обед", "lunch", "полдень", "noon")):
        return 12 * 60, 14 * 60
    if any(word in clause for word in ("вечер", "evening", "после работы", "after work", "ужин", "dinner")):
        return 18 * 60, 21 * 60 + 30
    if any(word in clause for word in ("ноч", "night")):
        return 22 * 60, 23 * 60 + 59
    return None


def _parse_weekdays(clause):
    days = set()
    if any(word in clause for word in ("будн", "weekday", "рабочи", "work day", "working day")):
        days |= {0, 1, 2, 3, 4}
    if any(word in clause for word in ("выходн", "weekend")):
        days |= {5, 6}
    if any(word in clause for word in ("каждый день", "ежедневно", "daily", "every day")):
        days |= set(range(7))
    words = re.findall(r"[a-zа-яё]+", clause)
    for day, stems in WEEKDAY_STEMS.items():
        for stem in stems:
            if len(stem) <= 3:
                if stem in words:
                    days.add(day)
            elif stem in clause:
                days.add(day)
    return days or None


def _parse_frequency(clause):
    if re.search(r"раз в месяц|ежемесячн|once a month|monthly|every month|каждый месяц", clause):
        return "monthly", 1
    match = re.search(r"(\d+|два|две|три|четыре|twice|three|four)\s*(?:раза?|times?)\s*(?:в|a|per)\s*(?:неделю|week)", clause)
    if match:
        word = match.group(1)
        number = {"два": 2, "две": 2, "три": 3, "четыре": 4, "twice": 2, "three": 3, "four": 4}.get(word)
        return "per_week", min(7, max(1, number or int(word)))
    if re.search(r"раз в недел|еженедельн|once a week|weekly|every week|каждую неделю", clause):
        return "weekly", 1
    return "each", 1


def parse_scenario(scenario):
    """Превращает свободный текст в список привычек. Понимает дни недели, интервалы времени и частоту."""
    habits = []
    text = (scenario or "").lower().replace("ё", "е")
    for clause in re.split(r"[.;,\n]|\s(?:а также|and also)\s", text):
        clause = clause.strip(" ,")
        if not clause:
            continue
        weekdays = _parse_weekdays(clause)
        window = _parse_window(clause)
        frequency, per_week = _parse_frequency(clause)
        income = any(word in clause for word in INCOME_KEYWORDS)
        categories = [name for name, keys in CATEGORY_KEYWORDS if any(key in clause for key in keys)]
        if income:
            habits.append(Habit("Salary", weekdays or set(range(7)), window or DEFAULT_WINDOWS["Salary"],
                                "monthly" if frequency == "each" else frequency, per_week, True, clause))
        for category in categories:
            habits.append(Habit(category, weekdays or set(range(7)), window or DEFAULT_WINDOWS[category],
                                frequency, per_week, False, clause))
    return habits


def form_seed(form):
    key = "|".join(str(getattr(form, name)) for name in (
        "bank_id", "account_holder", "iban", "currency", "date_from", "date_to", "opening_balance",
        "salary_amount", "salary_day", "scenario"))
    if form.seed is not None:
        return form.seed
    return int(hashlib.sha256(key.encode()).hexdigest()[:12], 16)


def _month_days(form, day_of_month):
    year, month = form.date_from.year, form.date_from.month
    while (year, month) <= (form.date_to.year, form.date_to.month):
        day = date(year, month, min(day_of_month, monthrange(year, month)[1]))
        if form.date_from <= day <= form.date_to:
            yield day
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)


def _weeks(form):
    """Список недель периода, каждая — список дат."""
    weeks, current = [], []
    day = form.date_from
    while day <= form.date_to:
        current.append(day)
        if day.weekday() == 6:
            weeks.append(current)
            current = []
        day += timedelta(days=1)
    if current:
        weeks.append(current)
    return weeks


def _merchant_for(category, country, rng):
    pool = [entry for entry in COUNTRIES[country]["pool"] if entry[1] == category]
    if not pool:
        pool = [entry for entry in COUNTRIES["GB"]["pool"] if entry[1] == category]
    if pool:
        return rng.choice(pool)[0]
    return f"Demo {category} Merchant"


def _amount_for(category, currency, rng):
    low, high = AMOUNT_RANGES.get(category, (5, 60))
    scale = CURRENCIES[currency]["scale"]
    cents = rng.randint(int(low * scale * 100), int(high * scale * 100))
    return (Decimal(cents) / 100).quantize(CENT)


def _time_in(window, rng):
    minute = rng.randint(window[0], max(window[0], window[1]))
    return f"{minute // 60:02d}:{minute % 60:02d}"


def _occurrences(habit, form, rng):
    """Даты операций для привычки согласно дням недели и частоте."""
    if habit.frequency == "monthly":
        day_of_month = form.salary_day if habit.income else rng.randint(2, 28)
        days = list(_month_days(form, day_of_month))
        if habit.weekdays != set(range(7)):
            days = [d if d.weekday() in habit.weekdays else _nearest(d, habit.weekdays, form) for d in days]
        return [d for d in days if d]
    result = []
    for week in _weeks(form):
        allowed = [d for d in week if d.weekday() in habit.weekdays]
        if not allowed:
            continue
        if habit.frequency == "weekly":
            result.append(rng.choice(allowed))
        elif habit.frequency == "per_week":
            result.extend(rng.sample(allowed, min(habit.per_week, len(allowed))))
        else:
            result.extend(d for d in allowed if rng.random() < 0.85)
    return result


def _nearest(day, weekdays, form):
    for delta in range(0, 7):
        for candidate in (day + timedelta(days=delta), day - timedelta(days=delta)):
            if candidate.weekday() in weekdays and form.date_from <= candidate <= form.date_to:
                return candidate
    return None


def fallback_transactions(form, rng=None):
    """Детерминированный генератор операций без ИИ. Учитывает сценарий, период и зарплату."""
    rng = rng or random.Random(form_seed(form))
    habits = parse_scenario(form.scenario)
    categories_in_scenario = {habit.category for habit in habits}
    salary_label = COUNTRIES[form.country]["salary_label"]
    rows = []

    # Зарплата из полей формы — главнее сценария.
    if form.salary_amount > 0:
        for day in _month_days(form, form.salary_day):
            rows.append({"date": day.isoformat(), "time": _time_in(DEFAULT_WINDOWS["Salary"], rng),
                         "merchant": form.salary_sender, "category": "Salary",
                         "description": f"{salary_label} · {form.salary_sender}", "amount": form.salary_amount})
        habits = [habit for habit in habits if not habit.income]

    for habit in habits:
        for day in _occurrences(habit, form, rng):
            if habit.income:
                amount = (form.salary_amount or _amount_for("Shopping", form.currency, rng) * 20).quantize(CENT)
                merchant = form.salary_sender or COUNTRIES[form.country]["employers"][0]
                description = f"{salary_label} · {merchant}"
            else:
                amount = -_amount_for(habit.category, form.currency, rng)
                merchant = _merchant_for(habit.category, form.country, rng)
                description = f"Card payment · {habit.category}"
            rows.append({"date": day.isoformat(), "time": _time_in(habit.window, rng), "merchant": merchant,
                         "category": habit.category, "description": description, "amount": amount})

    # Фон: продукты и регулярные платежи, если сценарий о них не говорит.
    baseline = [("Groceries", "per_week", 2), ("Utilities", "monthly", 1), ("Telecom", "monthly", 1)]
    if not habits:
        baseline += [("Transport", "per_week", 3), ("Cafe", "per_week", 2), ("Shopping", "weekly", 1),
                     ("Restaurant", "weekly", 1), ("Subscription", "monthly", 1)]
    for category, frequency, per_week in baseline:
        if category in categories_in_scenario:
            continue
        habit = Habit(category, set(range(7)), DEFAULT_WINDOWS[category], frequency, per_week)
        for day in _occurrences(habit, form, rng):
            description = "Direct debit" if frequency == "monthly" else "Card payment"
            rows.append({"date": day.isoformat(), "time": _time_in(habit.window, rng),
                         "merchant": _merchant_for(category, form.country, rng), "category": category,
                         "description": f"{description} · {category}",
                         "amount": -_amount_for(category, form.currency, rng)})
    rows.sort(key=lambda row: (row["date"], row["time"]))
    return rows


def build_fallback_statement(form, rng=None, warnings=None):
    rng = rng or random.Random(form_seed(form))
    rows, norm_warnings = normalize_transactions(fallback_transactions(form, rng), form.date_from, form.date_to)
    return compute_statement(form, rows, source="fallback", warnings=[*(warnings or []), *norm_warnings], rng=rng)


__all__ = [
    "CATEGORIES", "CENT", "Form", "FormError", "Habit", "build_fallback_statement", "compute_statement",
    "fallback_transactions", "format_iban", "generate_iban", "normalize_iban", "normalize_time",
    "normalize_transactions", "parse_form", "parse_scenario", "to_decimal", "validate_transaction",
]
