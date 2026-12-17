"""Latvian labels and input validation for the common Citadele test layout."""
from decimal import Decimal, ROUND_HALF_UP

LABELS = {
    'Sąskaitos išrašas': 'Konta pārskats',
    'Asmens kodas / dokumento nr.': 'Personas kods / Reģ. Nr.',
    'Sąskaitos numeris (IBAN)': 'Konta numurs (IBAN)',
    'Sąskaitos tipas': 'Konta veids',
    'Valiuta': 'Valūta',
    'Nuo': 'No', 'iki': 'līdz',
    'Pradinis likutis:': 'Sākuma atlikums:',
    'Data': 'Datums', 'Tipas': 'Veids',
    'Gavėjas / mokėtojas': 'Saņēmējs / maksātājs',
    'Paskirtis': 'Darījuma detaļas', 'Mokėjimo nr.': 'Maks. Nr.',
    'Banko nuor.': 'Trans. Nr.',
    'Deb. suma': 'Debets', 'Kred. suma': 'Kredīts',
    'Debeto apyvarta:': 'Debeta apgrozījums:',
    'Kredito apyvarta:': 'Kredīta apgrozījums:',
    'Galutinis likutis:': 'Beigu atlikums:',
    'Komisinis atlyginimas': 'Komisijas maksa',
    'Bendra įvykdytų mokėjimų suma be komisinių mokesčių': 'Veikto maksājumu kopsumma bez komisijas maksas',
}


def amount(value):
    if isinstance(value, bool):
        raise ValueError('Amount must be numeric')
    value = Decimal(str(value or '0').replace('−', '-').replace(' ', '').replace('\xa0', '').replace(',', ''))
    if not value.is_finite():
        raise ValueError('Amount must be finite')
    return value.quantize(Decimal('.01'), rounding=ROUND_HALF_UP)


def prepare(data):
    if not str(data.get('doc_nr') or data.get('id_code') or '').strip():
        raise ValueError('Personal/registration code is required')
    rows = data.get('transactions', [])
    if not isinstance(rows, list) or len(rows) > 2000 or not all(isinstance(t, dict) for t in rows):
        raise ValueError('A list of up to 2000 transactions is required')
    normalized = []
    for source in rows:
        tx = dict(source)
        credit = amount(tx.get('credit') or tx.pop('kred', None))
        debit = amount(tx.get('debit') or tx.pop('deb', None))
        if 'amount' in tx and not credit and not debit:
            movement = amount(tx['amount'])
            credit, debit = max(movement, 0), max(-movement, 0)
        if credit < 0 or debit < 0:
            raise ValueError('Credit/debit must be non-negative')
        for key in ('amount', 'deb', 'kred'):
            tx.pop(key, None)
        tx.update(credit=credit, debit=debit)
        if tx.get('type') == 'Payment':
            tx['type'] = 'Maksājums'
        normalized.append(tx)
    return dict(data, transactions=normalized, opening_balance=amount(data.get('opening_balance')),
                account_type=data.get('account_type') or 'C smart')
