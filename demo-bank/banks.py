"""Каталог доступных банков с исходными PDF-шаблонами."""
from copy import deepcopy
from native_banks import NATIVE_BANKS

BANKS = deepcopy(NATIVE_BANKS)
BANKS_BY_ID = {bank['id']: bank for bank in BANKS}


def list_banks():
    """Копии записей, чтобы вызывающий код не мог изменить каталог."""
    return deepcopy(BANKS)


def get_bank(bank_id):
    """Возвращает копию банка или None, если id неизвестен."""
    bank = BANKS_BY_ID.get(str(bank_id or '').strip().lower())
    return deepcopy(bank) if bank else None


def default_bank():
    return deepcopy(BANKS[0])
