"""Translate the common, reconciled statement into each engine's input schema."""
from datetime import date
from decimal import Decimal


def native_data(st):
    bank = st['bank']['id']
    def d(value, fmt='%d %b %Y'):
        return date.fromisoformat(value).strftime(fmt)
    start, end = st['date_from'], st['date_to']
    name, address = st['account_holder'], st['holder_address'].splitlines()
    fields = st.get('bank_fields', {})
    legacy = 'bank_fields' not in st
    # Older common-form documents always used LT Citadele / English EE Swedbank,
    # even when their unrestricted country dropdown said something else.
    template_country = ({'citadele':'LT','swedbank':'EE'}.get(bank,st['country'])
                        if legacy else st['country'])
    account = dict(account_name=name, account_number=fields.get('account_number') or st['iban'][-8:], sort_code=fields.get('sort_code') or '00-00-00',
                   iban=st['iban'], bic=st['bic'])
    opening, closing = st['opening_balance'], st['closing_balance']
    credit, debit = st['paid_in'], st['withdrawn']
    rows = st['transactions']
    def split(t, incoming, outgoing, fmt='%d %b %Y'):
        amount = Decimal(t['amount'])
        return dict(date=d(t['date'], fmt), description=t['merchant'],
                    **{incoming: str(amount) if amount > 0 else None,
                       outgoing: str(-amount) if amount < 0 else None}, balance=t['balance'])
    if bank == 'chase':
        return dict(account_holder=name, recipient_name=name,
                    customer_address=dict(recipient_name=name, lines=address), account_details=account,
                    period=f'{d(start, "%d %B %Y")} - {d(end, "%d %B %Y")}',
                    currency=dict(code=st['currency'], symbol=st['symbol']), summary=dict(opening_balance=opening),
                    transactions=[dict(date=d(t['date']), description=t['merchant'], type=t['description'] or 'Payment',
                                       amount=t['amount']) for t in rows])
    if bank == 'citadele':
        latvian = template_country == 'LV'
        return dict(country=template_country, language='lv' if latvian else 'lt',
                    account_holder=name, address=st['holder_address'], doc_nr=fields.get('personal_code','SAMPLE' if legacy else ''), iban=st['iban'],
                    account_type=fields.get('account_type') or ('C smart' if latvian else 'Atsiskaitomoji sąskaita'), currency=st['currency'],
                    date_from=d(start,'%d.%m.%Y'), date_to=d(end,'%d.%m.%Y'), opening_balance=opening,
                    transactions=[dict(date=d(t['date'],'%d.%m.%Y'), type='Payment', counterparty=t['merchant'],
                                       details=t['description'], payment_no=str(t['seq']), bank_ref='SAMPLE',
                                       credit=t['amount'] if Decimal(t['amount'])>0 else '',
                                       debit=str(-Decimal(t['amount'])) if Decimal(t['amount'])<0 else '') for t in rows])
    if bank in {'halifax','lloyds'}:
        summary=dict(money_in=credit, money_out=debit)
        if bank == 'halifax':
            summary.update(opening_balance=opening, closing_balance=closing,
                           opening_balance_date=d(start,'%d %B %Y'), closing_balance_date=d(end,'%d %B %Y'))
            data=dict(document_requested_by=dict(name=name,address_lines=address), account_details=account,
                      statement_date=d(end,'%d %B %Y'), period=dict(from_date=d(start,'%d %B %Y'),to_date=d(end,'%d %B %Y')))
        else:
            summary.update(balance_start=opening,balance_end=closing,
                           balance_start_date=d(start,'%d %B %Y'),balance_end_date=d(end,'%d %B %Y'))
            data=dict(customer=dict(name=name,address_lines=address),account=account,
                      statement_info=dict(statement_date=d(end,'%d %B %Y'),period_from=d(start,'%d %B %Y'),period_to=d(end,'%d %B %Y')))
        data.update(summary=summary,transactions=[dict(**split(t,'money_in','money_out','%d %b %y'), type='BGC' if Decimal(t['amount'])>0 else 'DEB') for t in rows])
        return data
    if bank == 'hsbc':
        return dict(account_name=name,recipient_address=[name,*address],sortcode=account['sort_code'],
                    account_number=account['account_number'],iban=st['iban'],bic=st['bic'],
                    statement_period=f'{d(start,"%d %B %Y")} to {d(end,"%d %B %Y")}',
                    brought_forward_date=d(start,'%d %b %y'),opening_balance=opening,
                    transactions=[dict(**{**split(t,'paid_in','paid_out','%d %b %y'),
                                          'description':[t['merchant'],t['description']]},type='CR' if Decimal(t['amount'])>0 else ')))') for t in rows])
    if bank == 'ing':
        return dict(account_info=dict(numar_extras='1',data_extras=d(end,'%d.%m.%Y'),numar_cont=st['iban'],
                                     valuta=st['currency'],nume_cont='Cont curent',titular_cont=name,cui=fields.get('registration_code',''),
                                     adresa_line1=st['holder_address'],adresa_line2=''),
                    summary=dict(sold_initial=opening,data_start=d(start,'%d.%m.%Y'),data_end=d(end,'%d.%m.%Y')),
                    transactions=[dict(date=d(t['date'],'%d.%m.%Y'),reference=str(t['seq']),beneficiary_lines=[t['merchant']],
                                       details_lines=[t['description']],amount=t['amount']) for t in rows])
    if bank == 'lhv':
        return dict(metadata=dict(company_name=name,address_lines=address,account_number=st['iban'],swift_bic=st['bic'],
                                  registry_code=fields.get('registration_code',''),period_start=d(start,'%d.%m.%Y'),period_end=d(end,'%d.%m.%Y'),
                                  currency=st['currency'],opening_balance=opening),
                    transactions=[dict(date=d(t['date'],'%d.%m.%Y'),sender_receiver_name=t['merchant'],
                                       description_lines=[t['description']],bank_reference_no=str(t['seq']),amount=t['amount']) for t in rows])
    if bank == 'natwest':
        return dict(statement_info=dict(account_name=name,account_number=account['account_number'],sort_code=account['sort_code'],
                    address_lines=[name,*address],statement_date=d(end).upper(),period_covered=f'{d(start).upper()} to {d(end).upper()}',
                    previous_balance=opening,previous_balance_od=Decimal(opening)<0,paid_in=credit,withdrawn=debit,
                    new_balance=closing,new_balance_od=Decimal(closing)<0,iban=st['iban'],bic=st['bic']),
                    transactions=[dict(**split(t,'paid_in','withdrawn'),is_od=Decimal(t['balance'])<0) for t in rows])
    if bank == 'revolut':
        return dict(customer=dict(name=name,address_lines=address,**{k:account[k] for k in ('iban','bic','sort_code','account_number')}),
                    currency=st['currency'],generated_date=d(end),start_date=d(start,'%d %B %Y'),end_date=d(end,'%d %B %Y'),
                    opening_balance=opening,summary=dict(opening_balance=opening),
                    transactions=[split(t,'money_in','money_out') for t in rows])
    if bank == 'starling':
        return dict(start_date=d(start,'%d/%m/%Y'),end_date=d(end,'%d/%m/%Y'),
                    customer_address=dict(recipient_name=name,lines=address),account_details=account,opening_balance=opening,
                    transactions=[dict(**split(t,'amount_in','amount_out','%d/%m/%Y'),type='FASTER PAYMENT' if Decimal(t['amount'])>0 else 'CARD PAYMENT') for t in rows])
    if bank == 'swedbank':
        latvian = template_country == 'LV'
        return dict(country=template_country,language='lv' if latvian else 'en',title='Konta pārskats' if latvian else 'Account statement',currency=st['currency'],
                    meta=dict(generatedAt=st['generated_at']),
                    labels=dict(debitTurnover=('Debeta apgrozījums ' if latvian else 'Debit turnover ')+st['currency'],creditTurnover=('Kredīta apgrozījums ' if latvian else 'Credit turnover ')+st['currency']),customer=dict(name=name,address=st['holder_address'],personalCode=fields.get('personal_code','SAMPLE' if legacy else ''),
                    account=st['iban'],period=f'{d(start,"%d.%m.%Y")} - {d(end,"%d.%m.%Y")}'),
                    bank=dict(name='Swedbank',address='Test sample',registerCode='SAMPLE',swiftBic=st['bic']),
                    summary=dict(openingBalanceDate=d(start,'%d.%m.%Y'),openingBalance=opening,
                                 closingBalanceDate=d(end,'%d.%m.%Y'),closingBalance=closing,debitTurnover=debit,creditTurnover=credit),
                    transactions=[dict(index=t['seq'],date=d(t['date'],'%d.%m.%Y'),party=t['merchant'],details=t['description'],
                                       amount=t['amount'],balance=t['balance']) for t in rows])
    if bank == 'wise':
        return dict(metadata=dict(currency=st['currency'],period_start=d(start,'%d %B %Y'),period_end=d(end,'%d %B %Y'),
                    generated_on=d(end,'%d %B %Y'),current_balance=closing,account_holder=dict(name=name,address_lines=address),
                    account_details=dict(currency=st['currency'],iban=st['iban'],account_number=account['account_number'],
                                         sort_code=account['sort_code'],swift_bic=st['bic'])),
                    transactions=[split(t,'incoming','outgoing','%d %B %Y') for t in rows])
    raise ValueError('Неизвестный исходный шаблон.')
