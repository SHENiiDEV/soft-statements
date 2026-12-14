"""Integration checks against every existing bank engine."""
from io import BytesIO

from pypdf import PdfReader
import pytest
from app import app
from native_banks import NATIVE_BANKS, samples
from test_app import form


@pytest.fixture
def client():
    with app.test_client() as client:
        with client.session_transaction() as session:
            session['user'] = 'test'
        yield client


def test_catalog_and_examples(client):
    response = client.get('/api/banks')
    assert response.status_code == 200 and len(response.json) == 12
    for bank in NATIVE_BANKS:
        items = client.get(f"/api/banks/{bank['id']}/samples").json
        assert items, bank['id']
        assert all(not x['name'].startswith('/') for x in items)
    assert client.get('/api/banks/unknown/samples').status_code == 404
    assert client.get('/api/banks/chase/samples/unknown').status_code == 404


@pytest.mark.parametrize('bank', NATIVE_BANKS, ids=lambda bank: bank['id'])
def test_native_form_generation(client, bank, tmp_path):
    fields = form(bank_id=bank['id'],country=bank['default_country'],currency=bank['default_currency'],
                  account_holder='Test Example', holder_address='1 Example Street, Test City',
                  date_from='2026-09-01', date_to='2026-09-30')
    preview = client.post('/api/preview',json=fields)
    assert preview.status_code == 201, preview.json
    result = client.post('/generate',json={'statement_id':preview.json['id']})
    assert result.status_code == 200, result.json
    reader = PdfReader(BytesIO(result.data))
    assert reader.pages
    for page in reader.pages:
        assert 'SAMPLE • ОБРАЗЕЦ • PROP' not in page.extract_text()
        assert 'Not a financial document' not in page.extract_text()
    (tmp_path/f"{bank['id']}.pdf").write_bytes(result.data)
    text = ' '.join(''.join(p.extract_text() for p in reader.pages).split())
    assert 'Test Example' in text
    assert '1 Example Street' in text
    if bank['id'] in {'chase', 'swedbank'}:
        negative = next(t['balance'] for t in preview.json['transactions'] if t['balance'].startswith('-'))
        expected = '-£' + negative[1:] if bank['id'] == 'chase' else negative
        assert expected in text, 'PDF must preserve the sign of a negative balance'
    # Cached PDF must never leak as bytes in JSON or change between downloads.
    assert client.get(f"/api/statements/{preview.json['id']}").status_code == 200
    assert client.post('/generate',json={'statement_id':preview.json['id']}).data == result.data


def test_native_input_errors(client):
    assert client.post('/api/native/preview',json=[]).status_code == 400
    assert client.post('/api/native/preview',json={'bank_id':'chase','data':{}}).status_code == 400
    result = client.post('/api/native/preview',json={'bank_id':'chase','data':{'transactions':[]}})
    assert result.status_code == 422
    assert client.post('/api/preview',json=form(bank_id='halifax',currency='EUR')).status_code == 400

# Every JSON shown in the selector must be usable by its native engine.
JSON_SAMPLES = [(bank['id'], sample) for bank in NATIVE_BANKS for sample in samples(bank['id']) if sample['kind'] == 'json']

@pytest.mark.parametrize('bank_id,sample', JSON_SAMPLES, ids=[f'{bank}-{sample["name"]}' for bank,sample in JSON_SAMPLES])
def test_existing_json_example(client, bank_id, sample):
    loaded = client.get(f"/api/banks/{bank_id}/samples/{sample['id']}")
    assert loaded.status_code == 200
    result = client.post('/api/native/preview',json={'bank_id':bank_id,'data':loaded.json})
    assert result.status_code == 201, result.json
    pdf = client.get(result.json['pdf_url'])
    assert pdf.status_code == 200
    assert all('SAMPLE • ОБРАЗЕЦ • PROP' not in page.extract_text() for page in PdfReader(BytesIO(pdf.data)).pages)

@pytest.mark.parametrize('bank', NATIVE_BANKS, ids=lambda bank: bank['id'])
def test_original_pdf_example(client, bank):
    sample = next(x for x in samples(bank['id']) if x['kind'] == 'pdf')
    result = client.get(f"/api/banks/{bank['id']}/samples/{sample['id']}")
    assert result.status_code == 200
    assert all('SAMPLE • ОБРАЗЕЦ • PROP' not in page.extract_text() for page in PdfReader(BytesIO(result.data)).pages)


def test_new_endpoints_require_login():
    with app.test_client() as guest:
        assert guest.get('/api/banks/chase/samples').status_code == 401
        assert guest.get('/api/banks/chase/samples/unknown').status_code == 401
        assert guest.post('/api/native/preview',json={}).status_code == 401


def test_inline_pdf(client):
    st = client.post('/api/preview',json=form()).json
    result = client.get(f"/api/statements/{st['id']}.pdf?inline=1")
    assert result.status_code == 200
    assert result.headers['Content-Disposition'].startswith('inline;')


def test_image_preview_and_paging(client):
    sample = next(x for x in samples('chase') if x['kind'] == 'json')
    raw = client.get(f"/api/banks/chase/samples/{sample['id']}").json
    result = client.post('/api/native/preview',json={'bank_id':'chase','data':raw}).json
    assert result['pages'] > 1
    for number in (1, result['pages']):
        image = client.get(f"/api/statements/{result['id']}/pages/{number}.png")
        assert image.status_code == 200 and image.data.startswith(b'\x89PNG')
    assert client.get(f"/api/statements/{result['id']}/pages/999.png").status_code == 404
    pdf = next(x for x in samples('lhv') if x['kind'] == 'pdf')
    base = f"/api/banks/lhv/samples/{pdf['id']}"
    assert client.get(base+'?info=1').json['pages'] >= 1
    assert client.get(base+'/pages/1.png').mimetype == 'image/png'
