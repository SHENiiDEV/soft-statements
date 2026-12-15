"""Run native generators with their original output. Never modify the source samples."""
import json
import logging
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock

from native_adapter import native_data
from native_banks import project

SWEDBANK_LOCK = Lock()  # legacy engine shares .cache files


class NativeError(ValueError):
    pass



def render_native(statement):
    bank_id = statement['bank']['id']
    if statement.get('_sample_pdf'):
        return statement['_sample_pdf']
    raw = statement.get('_native_data') or native_data(statement)
    from banks import get_bank
    country = raw.get('country')
    if country is not None and (not isinstance(country,str) or country not in get_bank(bank_id)['supported_countries']):
        raise NativeError('Для выбранного банка нет шаблона этой страны.')
    with TemporaryDirectory(prefix='statement-') as folder:
        source, target = Path(folder)/'input.json', Path(folder)/'output.pdf'
        source.write_text(json.dumps(raw, ensure_ascii=False), encoding='utf-8')
        if bank_id == 'swedbank':
            # Require just the rendering module: the CLI also changes data/language.
            script = "require('./src/generator').generateStatementPdf(JSON.parse(require('fs').readFileSync(process.argv[1],'utf8')),process.argv[2]).catch(e=>{console.error(e);process.exit(1)})"
            args = ['node', '-e', script, str(source), str(target)]
        else:
            args = [sys.executable, str(Path(__file__).with_name('native_worker.py')), bank_id, str(source), str(target)]
        try:
            if bank_id == 'swedbank':
                with SWEDBANK_LOCK:
                    result = subprocess.run(args,cwd=project(bank_id),capture_output=True,timeout=90)
            else:
                result = subprocess.run(args,cwd=project(bank_id),capture_output=True,timeout=90)
            if result.returncode or not target.exists():
                logging.error('Native renderer %s: %s',bank_id,result.stderr.decode(errors='replace')[-4000:])
                raise NativeError(f'Не удалось собрать PDF {bank_id}. Проверьте данные примера и зависимости генератора.')
            return target.read_bytes()
        except (OSError, subprocess.TimeoutExpired) as error:
            raise NativeError(f'Генератор {bank_id} недоступен или превысил время ожидания.') from error
