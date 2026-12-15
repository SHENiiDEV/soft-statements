"""Countries and input fields supported by installed templates, not a bank directory."""

def field(key, label, required=False, limit=80):
    return dict(key=key, label=label, required=required, max_length=limit)


def variants(bank_id, default_country):
    countries = {'citadele': ('LT', 'LV'), 'swedbank': ('EE', 'LV')}.get(bank_id, (default_country,))
    result = {}
    for country in countries:
        fields = []
        if bank_id == 'swedbank':
            fields.append(field('personal_code', 'Персональный код', True, 40))
        elif bank_id == 'citadele':
            fields.extend([field('personal_code', 'Персональный код / рег. номер' if country == 'LV' else 'Персональный код / номер документа', True, 40),
                           field('account_type', 'Тип счёта', False, 80)])
        elif bank_id in {'lhv', 'ing'}:
            fields.append(field('registration_code', 'Регистрационный код / CUI', False, 40))
        if country == 'GB':
            fields.extend([field('account_number', 'Номер счёта', False, 34),
                           field('sort_code', 'Sort code', False, 20)])
        result[country] = dict(country=country,
                               language={'LV':'lv','LT':'lt','RO':'ro'}.get(country,'en'), fields=fields)
    return result
