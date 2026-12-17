"""Edit native JSON and regenerate with the original bank renderer and fonts."""
from copy import deepcopy
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
import re
import uuid

from flask import jsonify,request
from document_editor import EditError
from native_adapter import native_data
from native_banks import sample_path,samples,project
from native_render import render_native

CENT=Decimal('.01')
ZERO=Decimal('0')


def amount(value):
    if value in (None,''):return ZERO
    if isinstance(value,bool):raise EditError('Сумма должна быть числом.')
    text=str(value).replace('−','-').replace('OD','').replace('£','').replace('€','').replace('$','').replace(' ','').replace('\xa0','')
    if ',' in text and '.' not in text and len(text.rsplit(',',1)[-1])<=2:text=text.replace(',','.')
    else:text=text.replace(',','')
    try:
        result=Decimal(text)
        if not result.is_finite() or abs(result)>Decimal('1000000000'):raise InvalidOperation
        return result.quantize(CENT,rounding=ROUND_HALF_UP)
    except (InvalidOperation,ValueError):raise EditError('Укажите корректную сумму, например 1250.50.') from None


def money(value,previous=None):
    prefix=next((x for x in ('£','€','$') if x in str(previous or '')),'')
    body=f'{abs(value):,.2f}' if ',' in str(previous or '') else f'{abs(value):.2f}'
    return ('-' if value<0 else '')+prefix+body


def reconcile(bank,raw):
    """Recompute every balance and native summary using Decimal, never trust submitted totals."""
    if not isinstance(raw,dict) or not isinstance(raw.get('transactions'),list) or len(raw['transactions'])>2000:
        raise EditError('Нужен JSON выписки со списком не более 2000 операций.')
    data=deepcopy(raw)
    if not all(isinstance(t,dict) for t in data['transactions']):raise EditError('Каждая операция должна быть объектом.')
    schemas={
        'chase':('summary','opening_balance',None,None),
        'citadele':(None,'opening_balance','credit','debit'),
        'halifax':('summary','opening_balance','money_in','money_out'),
        'hsbc':(None,'opening_balance','paid_in','paid_out'),
        'ing':('summary','sold_initial',None,None),
        'lhv':('metadata','opening_balance',None,None),
        'lloyds':('summary','balance_start','money_in','money_out'),
        'natwest':('statement_info','previous_balance','paid_in','withdrawn'),
        'revolut':('summary','opening_balance','money_in','money_out'),
        'starling':(None,'opening_balance','amount_in','amount_out'),
        'swedbank':('summary','openingBalance',None,None),
        'wise':('metadata','opening_balance','incoming','outgoing'),
    }
    if bank not in schemas:raise EditError('Банк не поддерживается.')
    parent,key,incoming,outgoing=schemas[bank]
    if parent and not isinstance(data.get(parent,{}),dict):raise EditError('Неверный формат реквизитов или итогов.')
    meta=data.setdefault(parent,{}) if parent else data
    def movement(tx):
        if bank=='natwest' and tx.get('is_brought_forward'):return ZERO,ZERO
        if incoming:
            credit,debit=amount(tx.get(incoming)),amount(tx.get(outgoing))
            if credit<0 or debit<0:raise EditError('В колонках прихода и расхода суммы должны быть положительными.')
            return credit,debit
        signed=amount(tx.get('amount'))
        return max(signed,ZERO),max(-signed,ZERO)
    if bank=='wise' and key not in meta:
        if data['transactions']:
            first=data['transactions'][0];credit,debit=movement(first)
            opening=amount(first.get('balance'))-credit+debit
        else:opening=amount(meta.get('current_balance'))
    else:
        opening=amount(meta.get(key,data.get('opening_balance',0)))
    if bank=='natwest' and meta.get('previous_balance_od'):opening=-abs(opening)
    meta[key]=money(opening,meta.get(key))
    balance=opening;paid_in=paid_out=ZERO;credits=debits=0
    for index,tx in enumerate(data['transactions'],1):
        credit,debit=movement(tx)
        paid_in+=credit;paid_out+=debit;credits+=int(credit>0);debits+=int(debit>0)
        balance+=credit-debit
        if incoming:
            tx[incoming]=money(credit) if credit else None
            tx[outgoing]=money(debit) if debit else None
        else:tx['amount']=money(credit-debit)
        tx['balance']=money(balance)
        if bank=='natwest':tx['is_od']=balance<0
        if bank=='swedbank':tx['index']=index
    def update(target,**values):
        for k,v in values.items():target[k]=money(v,target.get(k))
    if bank=='chase':update(meta,money_in=paid_in,money_out=paid_out,closing_balance=balance)
    elif bank=='halifax':update(meta,money_in=paid_in,money_out=paid_out,closing_balance=balance)
    elif bank=='lloyds':update(meta,money_in=paid_in,money_out=paid_out,balance_end=balance)
    elif bank=='ing':
        update(meta,total_creditari_sum=paid_in,total_debitari_sum=-paid_out,sold_final=balance)
        meta.update(total_creditari_count=credits,total_debitari_count=debits)
    elif bank=='revolut':
        data['opening_balance']=money(opening)
        update(meta,total_money_in=paid_in,total_money_out=paid_out,closing_balance=balance)
    elif bank=='natwest':
        update(meta,paid_in=paid_in,withdrawn=paid_out,new_balance=balance)
        meta.update(previous_balance_od=opening<0,new_balance_od=balance<0)
    elif bank=='swedbank':update(meta,creditTurnover=paid_in,debitTurnover=paid_out,closingBalance=balance)
    elif bank=='wise':meta['current_balance']=money(balance)
    return data,dict(opening_balance=money(opening),paid_in=money(paid_in),withdrawn=money(paid_out),closing_balance=money(balance),count=len(data['transactions']))


def _sample_json(bank,sid):
    path=sample_path(bank,sid)
    if path.suffix.lower()=='.json':return json.loads(path.read_text(encoding='utf-8'))
    def key(name):
        stem=re.sub(r'^(generated_|output_|sample_)','',name)
        return re.sub(r'(_statement_data|_statement|_data)$','',stem)
    matches=[s for s in samples(bank) if s['kind']=='json' and key(__import__('pathlib').Path(s['name']).stem)==key(path.stem)]
    if len(matches)==1:return json.loads(sample_path(bank,matches[0]['id']).read_text(encoding='utf-8'))
    raise EditError('Для этого PDF нет однозначного исходного JSON. Выберите JSON-пример банка или создайте новую выписку — тогда можно редактировать данные с пересчётом.')


def register_data_editor(app,login_required,statements,remember):
    from banks import get_bank
    def snapshot(st,page=1):
        import pymupdf
        with pymupdf.open(stream=st['_pdf'],filetype='pdf') as doc:
            if type(page) is not int or not 1<=page<=len(doc):raise EditError('Страница не найдена.')
            p=doc[page-1]
            return dict(id=st['id'],bank_name=st['bank']['name'],bank_id=st['bank']['id'],data=st['_native_data'],
                revision=st['_editor_revision'],can_undo=bool(st['_data_history']),summary=st['_summary'],
                page=page,pages=len(doc),width=p.rect.width,height=p.rect.height,pdf_url=f"/api/statements/{st['id']}.pdf")

    @app.post('/api/data-editor')
    @login_required
    def create_data_editor():
        data=request.get_json(silent=True)
        if not isinstance(data,dict):raise EditError('Выберите исходные данные выписки.')
        if data.get('statement_id'):
            if not isinstance(data['statement_id'],str):raise EditError('Неверный идентификатор.')
            source=statements.get(data['statement_id'])
            if not source:return jsonify(error='Выписка не найдена.'),404
            if source.get('_data_editor'):return jsonify(snapshot(source))
            if source.get('pdf_edited'):raise EditError('Для пересчёта откройте исходную выписку до текстовых правок PDF.')
            bank=source['bank'];raw=source.get('_native_data') or native_data(source)
        else:
            bank=get_bank(data.get('bank_id'))
            if not bank or not isinstance(data.get('sample_id'),str):raise EditError('Выберите пример банка.')
            raw=_sample_json(bank['id'],data['sample_id'])
        raw,summary=reconcile(bank['id'],raw)
        st=dict(id=uuid.uuid4().hex,bank=bank,date_from='edited',date_to='data',_native_data=raw,
                _data_editor=True,_editor_revision=0,_data_history=[],_summary=summary)
        st['_catalog_example']=bool(raw.get('_catalog_example'))
        st['_pdf']=render_native(st)
        remember(st)
        return jsonify(snapshot(st)),201

    @app.get('/api/data-editor/<editor_id>')
    @login_required
    def get_data_editor(editor_id):
        st=statements.get(editor_id)
        if not st or not st.get('_data_editor'):return jsonify(error='Документ не найден.'),404
        return jsonify(snapshot(st,request.args.get('page',1,type=int)))

    @app.post('/api/data-editor/<editor_id>/apply')
    @login_required
    def apply_data_editor(editor_id):
        data=request.get_json(silent=True)
        st=statements.get(editor_id)
        if not st or not st.get('_data_editor'):return jsonify(error='Документ не найден.'),404
        if not isinstance(data,dict) or type(data.get('revision')) is not int:raise EditError('Передайте версию и данные документа.')
        expected=st['_editor_revision']
        if expected!=data['revision']:return jsonify(error='Документ уже изменён. Откройте редактор заново.'),409
        if data.get('undo') is True:
            if not st['_data_history']:raise EditError('Нет сохранений для отмены.')
            raw=st['_data_history'].pop()
        else:
            raw=data.get('data')
            st['_data_history'].append(deepcopy(st['_native_data']))
            st['_data_history']=st['_data_history'][-8:]
        if st.get('_catalog_example') and isinstance(raw,dict):raw={**raw,'_catalog_example':True}
        st['_native_data'],st['_summary']=reconcile(st['bank']['id'],raw)
        st['_pdf']=render_native(st)
        st['_editor_revision']+=1
        if not statements.save_if_revision(editor_id,st,expected):return jsonify(error='Документ уже изменён. Откройте его заново.'),409
        return jsonify(snapshot(st))
