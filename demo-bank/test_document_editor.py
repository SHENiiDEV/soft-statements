from io import BytesIO
import hashlib

from pypdf import PdfReader
import pymupdf
import pytest
from app import app, STATEMENTS
from document_editor import EditError, edit_page, page_data
from native_banks import NATIVE_BANKS,samples,sample_path
from test_app import form


@pytest.fixture
def client():
    with app.test_client() as client:
        with client.session_transaction() as session: session['user']='test'
        yield client


def make_pdf():
    doc=pymupdf.open();p=doc.new_page()
    p.draw_rect((30,30,260,90),color=(0,0,1),fill=(.9,.95,1))
    p.insert_text((40,50),'Original Name',fontsize=10)
    p.insert_text((40,70),'Keep this line',fontsize=10)
    p.insert_text((300,50),'123.45',fontsize=10)
    p=doc.new_page();p.insert_text((40,50),'Second page',fontsize=10)
    return doc.tobytes()


def test_editor_preserves_other_text_graphics_and_pages():
    pdf=make_pdf();before=page_data(pdf,1)
    target=next(l for l in before['lines'] if l['text']=='Original Name')
    result=edit_page(pdf,1,[{'id':target['id'],'text':'Имя Пример'}])
    with pymupdf.open(stream=result,filetype='pdf') as doc:
        assert len(doc)==2
        assert 'Имя Пример' in doc[0].get_text()
        assert 'Original Name' not in doc[0].get_text()
        assert 'Keep this line' in doc[0].get_text()
        assert '123.45' in doc[0].get_text()
        assert len(doc[0].get_drawings())==1
        assert doc[1].get_text().strip()=='Second page'


def test_editor_rejects_bad_changes_atomically():
    pdf=make_pdf()
    for edits in ([],[{'id':'bad','text':'x'}],[{'id':'0','text':55}],
                  [{'id':'0','text':'x\ny'}],[{'id':'0','text':'X'*2001}],
                  [{'id':'0','text':'x'},{'id':'0','text':'y'}]):
        with pytest.raises(EditError):edit_page(pdf,1,edits)
    with pytest.raises(EditError):edit_page(pdf,99,[{'id':'0','text':'x'}])
    assert edit_page(pdf,1,[{'id':'0','text':'Original Name'}])==pdf


def test_editor_session_versions_undo_and_source_preservation(client):
    st=client.post('/api/preview',json=form(account_holder='Original Example')).json
    source=client.get(f"/api/statements/{st['id']}.pdf").data
    opened=client.post('/api/pdf-editor',json={'statement_id':st['id']})
    assert opened.status_code==201
    editor=opened.json
    line=next(l for l in editor['lines'] if 'Original' in l['text'])
    changed=client.post(f"/api/pdf-editor/{editor['id']}/apply",json={
        'revision':0,'page':1,'edits':[{'id':line['id'],'text':'Updated Example'}]})
    assert changed.status_code==200, changed.json
    assert changed.json['revision']==1 and changed.json['can_undo']
    updated=client.get(changed.json['pdf_url']).data
    assert 'Updated Example' in PdfReader(BytesIO(updated)).pages[0].extract_text()
    assert client.get(f"/api/statements/{st['id']}.pdf").data==source
    assert client.post(f"/api/pdf-editor/{editor['id']}/apply",json={
        'revision':0,'page':1,'edits':[{'id':line['id'],'text':'stale'}]}).status_code==409
    restored=client.post(f"/api/pdf-editor/{editor['id']}/apply",json={'revision':1,'undo':True})
    assert restored.status_code==200 and restored.json['revision']==2
    assert client.get(restored.json['pdf_url']).data==source
    assert client.get(f"/api/statements/{editor['id']}").status_code==200


@pytest.mark.parametrize('bank',NATIVE_BANKS,ids=lambda bank:bank['id'])
def test_original_bank_pdf_can_be_edited(client,bank):
    sample=next(s for s in samples(bank['id']) if s['kind']=='pdf')
    path=sample_path(bank['id'],sample['id']);original=hashlib.sha256(path.read_bytes()).digest()
    response=client.post('/api/pdf-editor',json={'bank_id':bank['id'],'sample_id':sample['id']})
    assert response.status_code==201,response.json
    editor=response.json
    line=next(l for l in editor['lines'] if l['editable'] and len(l['text'])>8)
    # A shorter replacement fits every bank's original geometry.
    edited=client.post(f"/api/pdf-editor/{editor['id']}/apply",json={
        'revision':0,'page':1,'edits':[{'id':line['id'],'text':'Edit 123'}]})
    assert edited.status_code==200,edited.json
    pdf=client.get(edited.json['pdf_url']).data
    assert 'Edit 123' in ''.join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages)
    assert hashlib.sha256(path.read_bytes()).digest()==original
    image=client.get(f"/api/statements/{editor['id']}/pages/1.png?revision=1")
    assert image.status_code==200 and image.data.startswith(b'\x89PNG')


def test_editor_auth_and_unknown_document():
    with app.test_client() as guest:
        assert guest.post('/api/pdf-editor',json={}).status_code==401
        assert guest.get('/api/pdf-editor/unknown').status_code==401
        assert guest.post('/api/pdf-editor/unknown/apply',json={}).status_code==401
        with guest.session_transaction() as session:session['user']='test'
        assert guest.get('/api/pdf-editor/unknown').status_code==404
        assert guest.post('/api/pdf-editor',json={'statement_id':'unknown'}).status_code==404


def test_source_json_export_matches_engine_input(client):
    from native_adapter import native_data
    st=client.post('/api/preview',json=form()).json
    raw=client.get(f"/api/statements/{st['id']}/data")
    assert raw.status_code==200
    assert raw.json==native_data(STATEMENTS[st['id']])
    download=client.get(f"/api/statements/{st['id']}/data?download=1")
    assert download.json==raw.json
    assert download.headers['Content-Disposition'].startswith('attachment;')
    edited=client.post('/api/pdf-editor',json={'statement_id':st['id']}).json
    assert client.get(f"/api/statements/{edited['id']}/data").status_code==400
