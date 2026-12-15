"""Existing statement projects exposed as templates, without changing their engines."""
from pathlib import Path
from functools import lru_cache
import os
from bank_variants import variants

ROOT = Path(__file__).resolve().parent.parent
# id, name, country, currency, colour
SPECS = (
    ('chase', 'Chase UK', 'GB', 'GBP', '#117aca'),
    ('citadele', 'Citadele', 'LT', 'EUR', '#d90730'),
    ('halifax', 'Halifax', 'GB', 'GBP', '#002855'),
    ('hsbc', 'HSBC', 'GB', 'GBP', '#db0011'),
    ('ing', 'ING', 'RO', 'RON', '#ff6200'),
    ('lhv', 'LHV', 'EE', 'EUR', '#202020'),
    ('lloyds', 'Lloyds Bank', 'GB', 'GBP', '#006a4d'),
    ('natwest', 'NatWest', 'GB', 'GBP', '#5a287d'),
    ('revolut', 'Revolut', 'GB', 'GBP', '#191c1f'),
    ('starling', 'Starling Bank', 'GB', 'GBP', '#7433ff'),
    ('swedbank', 'Swedbank', 'EE', 'EUR', '#f35b1c'),
    ('wise', 'Wise', 'GB', 'GBP', '#163300'),
)
NATIVE_BANKS = [dict(
    id=key, name=name, default_country=country, default_currency=currency,
    tagline='Существующий шаблон · исходная вёрстка PDF',
    legal_entity=f'{name} — тестовый образец', license_number='SAMPLE',
    bank_address='Тестовый шаблон', bic='DEMOZZXX', iban_bank_code='DEMO',
    palette=dict(primary=colour, accent=colour, header_bg='#ffffff', table_bg='#f3f4f6', text='#202020'),
    layout_style='native', layout_label='Исходный генератор из '+key+'-statement',
    statement_title='Account Statement', native=True,
) for key, name, country, currency, colour in SPECS]
NATIVE_IDS = {b['id'] for b in NATIVE_BANKS}
for _bank in NATIVE_BANKS:
    _bank['variants'] = variants(_bank['id'], _bank['default_country'])
    _bank['supported_countries'] = list(_bank['variants'])


@lru_cache(maxsize=256)
def _pdf_country(path, mtime_ns, size, default):
    """Legacy sample filenames do not identify their country. Cache by file revision."""
    try:
        import pymupdf
        with pymupdf.open(path) as doc:
            text = ' '.join(doc[0].get_text().casefold().split())
        if 'konta pārskats' in text or 'sākuma atlikums' in text:
            return 'LV'
    except (OSError,ValueError,RuntimeError,IndexError):
        pass
    return default


def project(bank_id):
    if bank_id not in NATIVE_IDS:
        raise ValueError('Неизвестный банк.')
    return ROOT / f'{bank_id}-statement'


def _sample_files(bank_id):
    import hashlib
    import json
    base = project(bank_id)
    private = Path(os.environ.get('PRIVATE_SAMPLES_DIR') or ROOT/'private-samples') / bank_id
    roots = [(base,''),(ROOT/'public-samples'/bank_id,'public/'),(private,'private/')]
    excluded = {'node_modules','assets','fonts','Fonts','__pycache__','extracted',
                'templates','diff_results','test_output','test_outputs','output_images','scripts','tools'}
    for directory,prefix in roots:
        if not directory.exists():continue
        for folder,dirs,filenames in os.walk(directory):
            dirs[:] = sorted(n for n in dirs if not n.startswith('.') and n not in excluded and not (Path(folder)/n).is_symlink())
            for name in sorted(filenames):
                path = Path(folder)/name
                if path.is_symlink() or path.suffix.lower() not in {'.json','.pdf'}:continue
                if not path.resolve().is_relative_to(directory.resolve()):continue
                if path.suffix.lower() == '.json':
                    try:
                        value=json.loads(path.read_text(encoding='utf-8'))
                        valid=isinstance(value,dict) and isinstance(value.get('transactions'),list)
                        valid |= bank_id == 'wise' and isinstance(value,list) and bool(value)
                        if not valid:continue
                    except (ValueError,OSError):continue
                elif any(word in path.stem.lower() for word in ('font','logo','stamp','debug','crop','unicode')):continue
                rel=prefix+path.relative_to(directory).as_posix()
                sid=hashlib.sha256(rel.encode()).hexdigest()[:16]
                country = next(b['default_country'] for b in NATIVE_BANKS if b['id']==bank_id)
                if path.suffix.lower()=='.json' and isinstance(value,dict):
                    country = value.get('country') or ('LV' if bank_id=='swedbank' and value.get('language')=='lv' else country)
                elif path.stem.lower().endswith(('-lv','_lv')):
                    country = 'LV'
                elif bank_id in {'citadele','swedbank'}:
                    stat=path.stat()
                    country=_pdf_country(str(path),stat.st_mtime_ns,stat.st_size,country)
                yield dict(id=sid,name=rel,kind=path.suffix[1:].lower(),country=country),path


def samples(bank_id,country=None):
    return [item for item,_ in _sample_files(bank_id) if country is None or item['country']==country]


def sample_path(bank_id,sample_id):
    for item,path in _sample_files(bank_id):
        if item['id']==sample_id:return path
    raise ValueError('Тестовый пример не найден.')
