from decimal import Decimal
from io import BytesIO
import pymupdf
import pytest
from app import app,STATEMENTS
from data_editor import reconcile,amount
from generator import parse_form,compute_statement
from native_adapter import native_data
from native_banks import NATIVE_BANKS,samples
from test_app import form


@pytest.fixture
def client():
    with app.test_client() as client:
        with client.session_transaction() as session:session['user']='test'
        yield client


def statement(bank):
    f=parse_form(form(bank_id=bank['id'],currency=bank['default_currency'],country=bank['default_country']))
    return compute_statement(f,[dict(date='2026-09-01',time='09:00',merchant='Income Example',amount=Decimal('100')),
                               dict(date='2026-09-02',time='10:00',merchant='Coffee Example',amount=Decimal('-10'))])


def change_amount(bank,row,value,income):
    fields={'citadele':('credit','debit'),'halifax':('money_in','money_out'),'hsbc':('paid_in','paid_out'),
            'lloyds':('money_in','money_out'),'natwest':('paid_in','withdrawn'),'revolut':('money_in','money_out'),
            'starling':('amount_in','amount_out'),'wise':('incoming','outgoing')}
    if bank in fields:row[fields[bank][0 if income else 1]]=value
    else:row['amount']=value if income else '-'+value


@pytest.mark.parametrize('bank',NATIVE_BANKS,ids=lambda bank:bank['id'])
def test_data_edit_reconciles_every_bank_and_reuses_original_fonts(client,bank):
    # Let the normal HTTP preview establish the workspace, then replace its synthetic rows.
    source=client.post('/api/preview',json=form(bank_id=bank['id'],currency=bank['default_currency'])).json
    base=STATEMENTS[source['id']]
    raw=native_data(statement(bank));base['_native_data']=raw
    STATEMENTS[source['id']]=base
    response=client.post('/api/data-editor',json={'statement_id':source['id']})
    assert response.status_code==201,response.json
    editor=response.json
    original=client.get(editor['pdf_url']).data
    raw=editor['data']
    change_amount(bank['id'],raw['transactions'][0],'200.00',True)
    change_amount(bank['id'],raw['transactions'][1],'25.00',False)
    raw['transactions'][1]['balance']='99999'
    edited=client.post(f"/api/data-editor/{editor['id']}/apply",json={'revision':0,'data':raw})
    assert edited.status_code==200,edited.json
    result=edited.json
    assert result['summary']['paid_in']=='200.00'
    assert result['summary']['withdrawn']=='25.00'
    assert result['summary']['closing_balance']=='275.00'
    assert result['data']['transactions'][1]['balance']=='275.00'
    exported=client.get(f"/api/statements/{editor['id']}/data").json
    assert exported==result['data']
    changed=client.get(result['pdf_url']).data
    with pymupdf.open(stream=original,filetype='pdf') as before,pymupdf.open(stream=changed,filetype='pdf') as after:
        assert {x[3] for p in before for x in p.get_fonts()}=={x[3] for p in after for x in p.get_fonts()}
        assert any('275' in p.get_text() for p in after)
    assert client.post(f"/api/data-editor/{editor['id']}/apply",json={'revision':0,'data':raw}).status_code==409
    restored=client.post(f"/api/data-editor/{editor['id']}/apply",json={'revision':1,'undo':True})
    assert restored.status_code==200 and restored.json['summary']['closing_balance']=='190.00'


def test_decimal_input_and_negative_debit():
    assert amount('12,50')==Decimal('12.50')
    assert amount('£1,250.50')==Decimal('1250.50')
    raw=native_data(statement(NATIVE_BANKS[1]));raw['transactions'][0]['credit']='-12'
    from document_editor import EditError
    with pytest.raises(EditError):reconcile('citadele',raw)
