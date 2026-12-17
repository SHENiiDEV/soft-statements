"""Authenticated browsing and selection of historical transaction examples."""
from decimal import Decimal
from flask import jsonify,request
import transaction_catalog as catalog
from banks import get_bank
from generator import parse_form,compute_statement,FormError
from native_adapter import native_data
from native_render import render_native


def register_catalog(app,login_required,remember):
    def bank_country(data):
        if not hasattr(data,'get'):raise ValueError('Ожидается JSON-объект.')
        bank=get_bank(data.get('bank_id'))
        country=str(data.get('country') or '').upper()
        if not bank or country not in bank['supported_countries']:raise ValueError('Выберите банк и доступную страну.')
        return bank,country

    @app.get('/api/catalog')
    @login_required
    def list_operations():
        try:
            bank,country=bank_country(request.args)
            if request.args.get('unknown')=='1':
                return jsonify(catalog.unresolved_merchants(bank['id'],request.args.get('search','')[:150],
                    request.args.get('limit',50,type=int),request.args.get('offset',0,type=int)))
            return jsonify(catalog.query_catalog(bank['id'],country,request.args.get('currency') or None,
                request.args.get('search','')[:150],request.args.get('unknown')=='1',request.args.get('synthetic')=='1',
                request.args.get('limit',100,type=int),request.args.get('offset',0,type=int)))
        except ValueError as error:return jsonify(error=str(error)),400

    @app.get('/api/catalog/sources')
    @login_required
    def list_sources():
        records=catalog.audit_catalog()
        bank=request.args.get('bank_id')
        return jsonify([r for r in records if not bank or r['bank_id']==bank])

    @app.post('/api/catalog/rebuild')
    @login_required
    def rebuild():
        return jsonify(catalog.build_catalog())

    @app.post('/api/catalog/country')
    @login_required
    def confirm_country():
        try:
            data=request.get_json(silent=True) or {};bank,country=bank_country(data)
            if data.get('merchants'):
                return jsonify(updated=catalog.confirm_merchants(bank['id'],data['merchants'],country),country=country)
            ids=data.get('ids')
            if not isinstance(ids,list) or not all(isinstance(i,str) for i in ids):raise ValueError('Выберите операции.')
            catalog.confirm_country(bank['id'],ids,country)
            return jsonify(updated=len(ids),country=country)
        except ValueError as error:return jsonify(error=str(error)),400

    def selected(data):
        bank,country=bank_country(data);ids=data.get('ids')
        if not isinstance(ids,list) or not 1<=len(ids)<=200 or not all(isinstance(i,str) for i in ids):raise ValueError('Выберите от 1 до 200 операций.')
        ids=list(dict.fromkeys(ids))
        with catalog.connect() as db:
            rows=db.execute(f'''SELECT o.*,s.name source_name,COALESCE(c.country,o.merchant_country) country
                FROM operations o JOIN sources s ON s.id=o.source_id LEFT JOIN country_overrides c ON c.operation_id=o.id
                WHERE o.id IN ({','.join('?' for _ in ids)})''',ids).fetchall()
        if len(rows)!=len(ids) or any(r['bank_id']!=bank['id'] or r['template_country']!=country for r in rows):
            raise ValueError('Выбранные операции должны относиться к одному банку и стране.')
        return bank,country,[dict(r) for r in sorted(rows,key=lambda r:(r['date'] or '',r['position']))]

    @app.post('/api/catalog/export')
    @login_required
    def export():
        try:
            bank,country,rows=selected(request.get_json(silent=True) or {})
            response=jsonify(bank_id=bank['id'],country=country,country_basis='account_template',transactions=rows)
            response.headers['Content-Disposition']=f'attachment; filename="{bank["id"]}-{country}-historical-operations.json"'
            return response
        except ValueError as error:return jsonify(error=str(error)),400

    @app.post('/api/catalog/preview')
    @login_required
    def preview():
        try:
            data=request.get_json(silent=True) or {};bank,country,rows=selected(data)
            if any(not r['date'] for r in rows):raise ValueError('У выбранных операций не распознана дата. Откройте исходный отчёт.')
            currencies={r['currency'] for r in rows}
            if len(currencies)!=1:raise ValueError('Для одного документа выберите операции в одной валюте.')
            fields=data.get('form')
            if not isinstance(fields,dict):raise ValueError('Заполните реквизиты документа.')
            fields={**fields,'bank_id':bank['id'],'country':country,'currency':next(iter(currencies)),
                    'date_from':rows[0]['date'],'date_to':rows[-1]['date'],'salary_amount':'0','scenario':'','use_ai':False}
            form=parse_form(fields)
            transactions=[dict(date=r['date'],time='00:00',merchant=r['merchant'],description=r['description'],
                               category=r['category'],amount=Decimal(r['amount'])) for r in rows]
            st=compute_statement(form,transactions,source='catalog')
            st['_catalog_example']=True
            st['_native_data']={**native_data(st),'_catalog_example':True}
            st['_catalog_sources']=[dict(id=r['id'],source=r['source_name']) for r in rows]
            st['_pdf']=render_native(st);remember(st)
            from pdf_preview import preview_response
            meta=preview_response(st['_pdf'])
            return jsonify(id=st['id'],pdf_url=f"/api/statements/{st['id']}.pdf",pages=meta.get_json()['pages'],
                           count=len(rows),date_from=st['date_from'],date_to=st['date_to'])
        except (ValueError,FormError) as error:return jsonify(error=str(error)),400
