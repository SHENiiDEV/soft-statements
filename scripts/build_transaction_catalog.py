"""Index local statement examples into a private, source-backed SQLite catalog."""
import argparse
import json
import sqlite3
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'demo-bank'))
from transaction_catalog import build_catalog,catalog_path

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=catalog_path())
    parser.add_argument('--export',type=Path,help='Private SQLite backup for transfer to the server')
    args=parser.parse_args()
    result=build_catalog(args.output)
    if args.export:
        if args.export.resolve()==args.output.resolve():parser.error('Export must differ from the working database')
        args.export.parent.mkdir(parents=True,exist_ok=True)
        with sqlite3.connect(args.output) as source,sqlite3.connect(args.export) as target:source.backup(target)
        args.export.chmod(0o600)
    print(json.dumps({'database':str(args.output),**result},ensure_ascii=False,indent=2))
