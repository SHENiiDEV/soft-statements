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


def test_explicit_proxy_mode_preserves_https_and_client_ip(tmp_path):
    import os,subprocess,sys
    from pathlib import Path
    env={**os.environ,'TRUST_PROXY':'1','STATEMENTS_DB':str(tmp_path/'proxy.sqlite3'),'OPENAI_API_KEY':''}
    script='''
from app import app
from flask import request
@app.get('/_proxy_test')
def proxy_test():
    return {'secure':request.is_secure,'client':request.remote_addr}
with app.test_client() as client:
    r=client.get('/_proxy_test',headers={'X-Forwarded-Proto':'https','X-Forwarded-For':'198.51.100.10'})
    assert r.json=={'secure':True,'client':'198.51.100.10'},r.json
'''
    result=subprocess.run([sys.executable,'-c',script],cwd=Path(__file__).parent,env=env,capture_output=True,text=True)
    assert result.returncode==0,result.stderr
