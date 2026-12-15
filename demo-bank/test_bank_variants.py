from io import BytesIO
from decimal import Decimal
import pytest
from pypdf import PdfReader
from app import app
from generator import parse_form, compute_statement, FormError
from native_adapter import native_data
from native_render import render_native
from data_editor import reconcile
from test_app import form


def test_supported_countries_are_enforced_by_both_apis():
    with app.test_client() as client:
        with client.session_transaction() as session:session['user']='test'
        banks={b['id']:b for b in client.get('/api/banks').json}
        assert banks['citadele']['supported_countries']==['LT','LV']
        assert banks['swedbank']['supported_countries']==['EE','LV']
        assert banks['chase']['supported_countries']==['GB']
        assert client.post('/api/preview',json=form(country='EE')).status_code==400
        assert client.get('/api/iban?bank_id=citadele&country=EE').status_code==400
        assert client.get('/api/banks/citadele/samples?country=EE').status_code==400
        latvia=client.get('/api/banks/citadele/samples?country=LV').json
        assert {s['kind'] for s in latvia}=={'json','pdf'}
        assert all(s['country']=='LV' for s in latvia)
        response=client.post('/api/preview',json=form(bank_id='swedbank',country='LV',personal_code=''))
        assert response.status_code==400 and 'код' in response.json['error']


@pytest.mark.parametrize('bank,country',[('citadele','LT'),('citadele','LV'),('swedbank','EE'),('swedbank','LV')])
def test_personal_code_required_and_preserved(bank,country):
    with pytest.raises(FormError,match='код'):
        parse_form(form(bank_id=bank,country=country,personal_code=''))
    st=compute_statement(parse_form(form(bank_id=bank,country=country)),[])
    raw=native_data(st)
    assert (raw['doc_nr'] if bank=='citadele' else raw['customer']['personalCode'])=='TEST-CODE-000'
    assert raw['language']==('lv' if country=='LV' else ('lt' if country=='LT' else 'en'))


def test_latvia_pdf_editor_recalculates_and_keeps_test_label():
    st=compute_statement(parse_form(form(country='LV')), [dict(date='2026-09-01',time='12:00',merchant='Test Example',amount=Decimal('-12.50'))])
    raw=native_data(st)
    raw['transactions'][0]['debit']='25.00'
    raw,summary=reconcile('citadele',raw)
    assert summary['closing_balance']=='75.00'
    pdf=render_native({'bank':st['bank'],'_native_data':raw})
    pages=PdfReader(BytesIO(pdf)).pages
    assert len(pages)==1
    text=pages[0].extract_text()
    for expected in ['Konta pārskats','Personas kods','TEST-CODE-000','75.00','TESTA PARAUGS','ТЕСТОВЫЙ ОБРАЗЕЦ']:
        assert expected in text


def test_latvia_test_label_on_every_page():
    st=compute_statement(parse_form(form(country='LV')), [dict(date='2026-09-01',time='12:00',merchant='Test Example',amount=Decimal('-1')) for _ in range(90)])
    pages=PdfReader(BytesIO(render_native(st))).pages
    assert len(pages)>1
    assert all('ТЕСТОВЫЙ ОБРАЗЕЦ' in page.extract_text() for page in pages)


def test_bank_fields_reach_native_data_but_not_ai_prompt():
    import ai
    f=parse_form(form(country='LV',personal_code='PRIVATE-TEST-ID',account_type='Test account'))
    raw=native_data(compute_statement(f,[]))
    assert raw['doc_nr']=='PRIVATE-TEST-ID' and raw['account_type']=='Test account'
    assert 'PRIVATE-TEST-ID' not in str(ai.build_messages(f))
    with pytest.raises(FormError,match='IBAN'):
        parse_form(form(country='LV',iban='LT00DEMO0000000000000'))


@pytest.mark.parametrize('bank,old_country,rendered_country',[('citadele','EE','LT'),('swedbank','LV','EE')])
def test_legacy_documents_keep_their_actual_template(bank,old_country,rendered_country):
    st=compute_statement(parse_form(form(bank_id=bank)),[])
    st.pop('bank_fields')
    st['country']=old_country
    raw=native_data(st)
    assert raw['country']==rendered_country
    assert raw['language']==('lt' if bank=='citadele' else 'en')
    assert (raw['doc_nr'] if bank=='citadele' else raw['customer']['personalCode'])=='SAMPLE'


def test_legacy_pdf_sample_country_is_detected_from_its_contents(tmp_path,monkeypatch):
    from native_banks import ROOT,samples
    folder=tmp_path/'citadele'
    folder.mkdir()
    (folder/'arbitrary-name.pdf').write_bytes((ROOT/'public-samples/citadele/example-lv.pdf').read_bytes())
    monkeypatch.setenv('PRIVATE_SAMPLES_DIR',str(tmp_path))
    assert any(s['name']=='private/arbitrary-name.pdf' for s in samples('citadele','LV'))
    assert not any(s['name']=='private/arbitrary-name.pdf' for s in samples('citadele','LT'))
