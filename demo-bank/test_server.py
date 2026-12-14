from app import app
from statement_store import StatementStore
from test_app import form


def test_statements_are_private_to_browser_session():
    a=app.test_client();b=app.test_client()
    for client in (a,b):
        with client.session_transaction() as session:session['user']='same-login'
    st=a.post('/api/preview',json=form()).json
    assert a.get(f"/api/statements/{st['id']}").status_code==200
    assert b.get(f"/api/statements/{st['id']}").status_code==404
    assert b.get(f"/api/statements/{st['id']}.pdf").status_code==404
    assert b.post('/api/data-editor',json={'statement_id':st['id']}).status_code==404


def test_storage_survives_new_process_instance_and_revision_conflicts(tmp_path):
    path=tmp_path/'data.sqlite3';one=StatementStore(path)
    one['x']={'id':'x','_pdf':b'%PDF-test','_editor_revision':0,'_editor_history':[b'old'],'_data_history':[{'a':1}]}
    two=StatementStore(path);item=two['x']
    assert item['_pdf']==b'%PDF-test' and item['_editor_history']==[b'old']
    item['_editor_revision']=1
    assert two.save_if_revision('x',item,0)
    assert not one.save_if_revision('x',item,0)
    assert one['x']['_editor_revision']==1
