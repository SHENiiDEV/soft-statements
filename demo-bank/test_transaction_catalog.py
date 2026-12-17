import json
from io import BytesIO
from pathlib import Path
import pytest
from pypdf import PdfReader
import transaction_catalog as catalog
from app import app
from native_banks import ROOT,NATIVE_BANKS
from test_app import form


@pytest.mark.parametrize('descriptor,country',[
    ('RIMI GALLERIA RIGA LV UV645104','LV'),('BOLT.EU /AUTH Tallinn EE','EE'),
    ('Spotify Stockholm SE','SE'),('WWW.PV.LV',None),
    ('SIA Company SWEDBANK AS IN LATVIA SWEDBANK AS',None),('Bakery',None),
    ('Shop London GBR','GB')])
def test_country_is_not_inferred_from_bank_or_domain(descriptor,country):
    assert catalog.country_of(descriptor)[0]==country


@pytest.mark.parametrize('bank',NATIVE_BANKS,ids=lambda bank:bank['id'])
def test_all_native_json_schemas_are_supported(bank):
    raw=json.loads((ROOT/'public-samples'/bank['id']/'example.json').read_text())
    rows,currency,year=catalog.json_rows(bank['id'],raw)
    normalized=[catalog.normalize(bank['id'],row,currency,bank['default_country'],True,year) for row in rows]
    expenses=[r for r in normalized if not r['exclusion']]
    assert expenses,bank['id']
    assert all(r['date'] and r['amount'].startswith('-') for r in expenses)
    assert all(r['merchant_country']==bank['default_country'] for r in expenses)


@pytest.fixture
def dataset(tmp_path,monkeypatch):
    path=tmp_path/'input.json'
    rows=[dict(date='02.01.2021',type='PIRKUMS',counterparty='RIMI RIGA LV UV0001',debit='12.50',details='Card payment'),
          dict(date='03.01.2021',type='PIRKUMS',counterparty='Shop Tallinn EE',debit='8.00',details='Card payment'),
          dict(date='04.01.2021',type='PIRKUMS',counterparty='Bakery',debit='3.00',details='Card payment'),
          dict(date='05.01.2021',type='Transfer',counterparty='Private Person',debit='15.00'),
          dict(date='06.01.2021',type='Salary',counterparty='Company',credit='100.00'),
          dict(date='07.01.2021',type='PIRKUMS',counterparty='Revolut',debit='10.00')]
    path.write_text(json.dumps({'country':'LV','currency':'EUR','transactions':rows}))
    def files(bank):
        if bank=='citadele':yield {'name':'input.json','kind':'json','country':'LV'},path
    monkeypatch.setattr(catalog,'_sample_files',files)
    db=tmp_path/'catalog.sqlite3';monkeypatch.setenv('TRANSACTION_CATALOG_DB',str(db))
    result=catalog.build_catalog(db)
    assert result['operations']==3
    return db,files


def test_country_filters_and_manual_confirmation_survive_rebuild(dataset):
    db,_=dataset
    lv=catalog.query_catalog('citadele','LV',path=db,basis='merchant')
    ee=catalog.query_catalog('citadele','EE',path=db,basis='merchant')
    unknown=catalog.query_catalog('citadele','LV',unknown=True,path=db,basis='merchant')
    assert lv['total']==ee['total']==unknown['total']==1
    assert lv['items'][0]['amount']=='-12.50'
    assert lv['items'][0]['date']=='2021-01-02'
    oid=unknown['items'][0]['id'];catalog.confirm_country('citadele',[oid],'LV',db)
    catalog.build_catalog(db)
    assert catalog.query_catalog('citadele','LV',path=db,basis='merchant')['total']==2
    with pytest.raises(ValueError):catalog.confirm_country('citadele',[ee['items'][0]['id']],'LV',db)


def test_imported_snapshot_is_not_lost_when_originals_are_missing(dataset,monkeypatch):
    db,_=dataset
    monkeypatch.setattr(catalog,'_sample_files',lambda bank:iter(()))
    result=catalog.build_catalog(db)
    assert result['operations']==3
    assert catalog.query_catalog('citadele','LV',path=db,basis='merchant')['total']==1
    assert catalog.audit_catalog(db)[0]['status']=='snapshot'


def test_unresolved_vendor_confirmation_is_grouped_and_never_changes_explicit_country(dataset):
    db,_=dataset
    groups=catalog.unresolved_merchants('citadele',path=db)
    assert groups['total']==1 and groups['items'][0]['merchant']=='Bakery'
    assert catalog.confirm_merchants('citadele',['Bakery'],'LV',db)==1
    assert catalog.query_catalog('citadele','LV',path=db,basis='merchant')['total']==2
    assert catalog.query_catalog('citadele','EE',path=db,basis='merchant')['total']==1


def test_source_selection_uses_historical_dates_and_rejects_foreign_country(dataset):
    with app.test_client() as client:
        assert client.get('/api/catalog?bank_id=citadele&country=LV').status_code==401
        with client.session_transaction() as session:session['user']='test'
        lv=next(r for r in client.get('/api/catalog?bank_id=citadele&country=LV').json['items'] if r['amount']=='-12.50')
        # Estonia is a valid seller country, but not a Citadele template country.
        ee=catalog.query_catalog('citadele','EE',basis='merchant')['items'][0]
        assert client.post('/api/catalog/export',json={'bank_id':'citadele','country':'LT','ids':[ee['id']]}).status_code==400
        assert client.post('/api/catalog/export',json={'bank_id':'citadele','country':'LV','ids':[ee['id']]}).status_code==200
        assert client.get('/api/catalog?bank_id=citadele&country=LV').json['total']==3
        response=client.post('/api/catalog/preview',json={'bank_id':'citadele','country':'LV','ids':[lv['id']], 'form':form(country='LV')})
        assert response.status_code==200,response.json
        assert response.json['date_from']==response.json['date_to']=='2021-01-02'
        pdf=client.get(response.json['pdf_url'])
        assert 'ТЕСТОВЫЙ ОБРАЗЕЦ' in ' '.join(PdfReader(BytesIO(pdf.data)).pages[0].extract_text().split())
        editor=client.post('/api/data-editor',json={'statement_id':response.json['id']}).json
        raw=editor['data'];raw.pop('_catalog_example')
        updated=client.post(f"/api/data-editor/{editor['id']}/apply",json={'revision':0,'data':raw})
        assert updated.status_code==200,updated.json
        assert updated.json['data']['_catalog_example'] is True


def test_pdf_split_font_minus_sign_is_preserved(tmp_path):
    import pymupdf
    path=tmp_path/'split-minus.pdf'
    with pymupdf.open() as doc:
        p=doc.new_page(width=612,height=792)
        for x,y,text in [(53,210,'Datums'),(55,250,'02.01.2021'),(116,250,'PIRKUMS'),(116,262,'RIMI RIGA LV')]:
            p.insert_text((x,y),text,fontsize=8)
        p.insert_text((535,250),'-',fontname='hebo',fontsize=8)
        p.insert_text((540,250),'3.50',fontname='helv',fontsize=8)
        p.draw_line((50,235),(563,235));p.draw_line((50,275),(563,275))
        doc.save(path)
    rows,currency,year=catalog.pdf_rows('citadele',path,'LV')
    assert len(rows)==1
    op=catalog.normalize('citadele',rows[0],currency,'LV',False,year)
    assert op['amount']=='-3.50' and op['merchant_country']=='LV'
    assert not op['exclusion']


def test_identifiers_are_removed_from_example_text():
    text=catalog.clean('Card 490847******7459 LV50PARX0017016130003 REF: ABC123 290300-20619')
    assert not any(token in text for token in ('7459','PARX','ABC123','20619'))


def test_repeated_sources_collapse_but_repeated_purchases_in_one_source_remain(dataset):
    db,_=dataset
    with catalog.connect(db) as connection:
        row=dict(connection.execute('SELECT * FROM operations ORDER BY date LIMIT 1').fetchone())
        keys=list(row)
        sql=f'INSERT INTO operations ({",".join(keys)}) VALUES ({",".join("?" for _ in keys)})'
        repeat={**row,'id':'same-source-second-purchase','position':99}
        copy={**row,'id':'another-source-copy','source_id':'copy-source'}
        source=dict(connection.execute('SELECT * FROM sources LIMIT 1').fetchone())
        source['id']='copy-source';source['name']='copy.json'
        connection.execute(f'INSERT INTO sources ({",".join(source)}) VALUES ({",".join("?" for _ in source)})',list(source.values()))
        connection.executemany(sql,[[r[k] for k in keys] for r in [repeat,copy]])
    result=catalog.query_catalog('citadele','LV',path=db)
    assert result['total']==4
    assert max(r['repeated_sources'] for r in result['items'])==2


def test_pdf_rows_do_not_borrow_previous_merchants_or_private_payments(tmp_path):
    import pymupdf
    path=tmp_path/'rows.pdf'
    with pymupdf.open() as doc:
        page=doc.new_page(width=595,height=842)
        page.insert_text((40,200),'Date',fontsize=10)
        for y,merchant,kind,amount in [(250,'Corner Shop','Purchase','-3.50'),(280,'To Private Person','Payment','-9.00'),(310,'Bakery','Purchase','-4.00')]:
            for x,dy,text in [(40,0,'02 Jan 2021'),(100,-1,merchant),(100,8,kind),(440,0,amount)]:
                page.insert_text((x,y+dy),text,fontsize=8)
        page.draw_rect((39,220,560,360))
        doc.save(path)
    rows,currency,year=catalog.pdf_rows('chase',path,'GB')
    normalized=[catalog.normalize('chase',row,currency,'GB',False,year) for row in rows]
    assert [r['merchant'] for r in normalized]==['Corner Shop','To Private Person','Bakery']
    assert normalized[1]['exclusion']
    assert normalized[2]['description']=='Bakery Purchase'


def test_non_object_api_payload_returns_validation_error(dataset):
    with app.test_client() as client:
        with client.session_transaction() as session:session['user']='test'
        assert client.post('/api/catalog/export',json=['invalid']).status_code==400


@pytest.mark.parametrize('value,expected',[( ['03.08.2026'],'2026-08-03'),('4 Sept 2025','2025-09-04'),('15 October 2025 Card ending in 1234 Example Person','2025-10-15')])
def test_source_date_variants(value,expected):
    assert catalog.parse_date(value)==expected


def test_wise_card_metadata_is_not_part_of_reusable_description():
    op=catalog.normalize('wise',dict(date='15 October 2025',desc='Card transaction of 12.00 EUR issued by Bakery',outgoing='12',
        sub_items=['15 October 2025 Card ending in 1234 Example Person Transaction: CARD-123']), 'EUR','GB',False)
    assert op['date']=='2025-10-15'
    assert 'Example Person' not in op['description'] and '1234' not in op['description']


def test_hsbc_amount_on_last_description_line(tmp_path):
    import pymupdf
    path=tmp_path/'hsbc.pdf'
    with pymupdf.open() as doc:
        page=doc.new_page(width=595,height=842)
        page.insert_text((53,200),'Date',fontsize=8)
        for y,merchant,amount in [(250,'Bakery','3.50'),(285,'Corner Shop','4.00')]:
            for x,dy,text in [(53,0,'02 Jan 21'),(112,0,')))'),(139,0,merchant),(139,12,'London'),(370,12,amount)]:
                page.insert_text((x,y+dy),text,fontsize=8)
        doc.save(path)
    rows,currency,year=catalog.pdf_rows('hsbc',path,'GB')
    records=[catalog.normalize('hsbc',row,currency,'GB',False,year) for row in rows]
    assert [r['merchant'] for r in records]==['Bakery','Corner Shop']
    assert all(r['date']=='2021-01-02' for r in records)
    assert 'Corner Shop' not in records[0]['description']


def test_catalog_preview_marks_a_non_citadele_template():
    from generator import parse_form,compute_statement
    from native_render import render_native
    from decimal import Decimal
    st=compute_statement(parse_form(form(bank_id='chase',country='GB',currency='GBP')),
        [dict(date='2026-09-02',time='00:00',merchant='Example Bakery',description='Purchase',category='Other',amount=Decimal('-3.50'))],source='catalog')
    st['_catalog_example']=True
    data=render_native(st)
    assert all('ТЕСТОВЫЙ ОБРАЗЕЦ' in ' '.join(page.extract_text().split()) for page in PdfReader(BytesIO(data)).pages)



def test_incoming_label_is_not_imported_as_purchase_even_if_source_column_is_debit():
    assert catalog.expense_reason('Example UAB','ĮEINANTIS MOMENTINIS MOKĖJIMAS','',catalog.money('-12'))=='incoming_label'


def test_snapshot_recategorization_preserves_source_data(dataset,monkeypatch):
    db,_=dataset
    with catalog.connect(db) as conn:
        conn.execute("UPDATE operations SET description='Uber Eats', category='Taxi' WHERE merchant='Bakery'")
    monkeypatch.setattr(catalog,'_sample_files',lambda bank:iter(()))
    catalog.build_catalog(db)
    item=catalog.query_catalog('citadele','LV',search='Bakery',path=db)['items'][0]
    assert (item['category'],item['date'],item['amount'])==('Restaurant','2021-01-04','-3.00')


def test_demo_only_is_distinct_from_empty_search(dataset):
    db,_=dataset
    assert not catalog.query_catalog('citadele','LV',search='missing',path=db)['demo_only']
    with catalog.connect(db) as conn:
        conn.execute('UPDATE operations SET synthetic=1')
    assert catalog.query_catalog('citadele','LV',path=db)['demo_only']
    assert not catalog.query_catalog('citadele','LT',path=db)['demo_only']
    assert catalog.query_catalog('citadele','LV',synthetic=True,path=db)['total']==3
