"""Generate synthetic fixtures and a resource-only ING template for public distribution."""
from pathlib import Path
import sys
import json
import pymupdf

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'demo-bank'))
from native_banks import NATIVE_BANKS
from native_adapter import native_data
from generator import build_fallback_statement,parse_form
from native_render import render_native


def clean_ing_resources():
    source=ROOT/'ing-statement/samples/ing_statement_sample.pdf'
    target=ROOT/'ing-statement/assets/ing-resources.pdf'
    if not source.exists():
        if target.exists():return
        raise RuntimeError('ING resources are missing')
    target.parent.mkdir(parents=True,exist_ok=True)
    with pymupdf.open(source) as original,pymupdf.open() as out:
        out.insert_pdf(original,from_page=0,to_page=0,annots=False,links=False)
        for _ in range(21):out.new_page()
        out.insert_pdf(original,from_page=22,to_page=22,annots=False,links=False)
        for page in out:
            xref=out.get_new_xref();out.update_object(xref,'<<>>');out.update_stream(xref,b'')
            page.set_contents(xref)
        out.set_metadata({})
        out.save(target,garbage=4,deflate=True)
    with pymupdf.open(target) as doc:
        assert len(doc)==23 and not any(p.get_text().strip() for p in doc)


def build():
    clean_ing_resources()
    for bank in NATIVE_BANKS:
        data=dict(bank_id=bank['id'],country=bank['default_country'],currency=bank['default_currency'],
                  account_holder='Test Example',holder_address='1 Example Street, Test City',
                  personal_code='TEST-CODE-000',
                  iban='',date_from='2026-09-01',date_to='2026-09-30',opening_balance='100',
                  salary_amount='1500.50',salary_day=5,salary_sender='Example Software Ltd',
                  scenario='Coffee on weekday mornings. Groceries twice a week.',use_ai=False,seed=42)
        st=build_fallback_statement(parse_form(data))
        st['generated_at']='2026-10-01 12:00'
        directory=ROOT/'public-samples'/bank['id'];directory.mkdir(parents=True,exist_ok=True)
        (directory/'example.json').write_text(json.dumps(native_data(st),ensure_ascii=False,indent=2))
        (directory/'example.pdf').write_bytes(render_native(st))
        print(bank['id']+': synthetic JSON + PDF')


if __name__=='__main__':build()
