"""Compare the rendered public test fixtures page by page with Poppler at 144 dpi."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'demo-bank'))
from native_banks import NATIVE_BANKS
from native_render import render_native


def raster(path, number):
    with TemporaryDirectory() as work:
        prefix = Path(work) / 'page'
        subprocess.run(['pdftoppm', '-r', '144', '-f', str(number), '-l', str(number),
                        '-singlefile', '-png', str(path), str(prefix)], check=True)
        with Image.open(prefix.with_suffix('.png')) as page:
            return page.convert('RGB')


def compare(reference, actual):
    with pymupdf.open(reference) as expected, pymupdf.open(actual) as result:
        if len(expected) != len(result):
            return {'error': f'pages {len(expected)} vs {len(result)}'}
        changes = []
        for n in range(1, len(expected) + 1):
            before, after = raster(reference, n), raster(actual, n)
            if before.size != after.size or expected[n-1].rect != result[n-1].rect:
                return {'error': f'page size changed on page {n}'}
            diff = ImageChops.difference(before, after)
            red, green, blue = diff.split()
            mask = ImageChops.lighter(red, ImageChops.lighter(green, blue))
            changes.append(before.width * before.height - mask.histogram()[0])
        return {'pages': len(changes), 'different_pixels': changes}


def main():
    report = {}
    with TemporaryDirectory() as work:
        for bank in NATIVE_BANKS:
            for country in bank['supported_countries']:
                key = f"{bank['id']}-{country}"
                name = 'example' if country == bank['default_country'] else 'example-' + country.lower()
                base = ROOT / 'public-samples' / bank['id'] / name
                if not all(base.with_suffix(ext).is_file() for ext in ('.pdf', '.json')):
                    report[key] = {'error': 'missing fixture'}
                    continue
                raw = json.loads(base.with_suffix('.json').read_text())
                if raw.get('country', bank['default_country']) != country:
                    report[key] = {'error': 'wrong country'}
                    continue
                actual = Path(work) / (key + '.pdf')
                actual.write_bytes(render_native({'bank': bank, '_native_data': raw}))
                report[key] = compare(base.with_suffix('.pdf'), actual)
    print(json.dumps(report, indent=2))
    return int(any('error' in row or any(row['different_pixels']) for row in report.values()))


if __name__ == '__main__':
    sys.exit(main())
