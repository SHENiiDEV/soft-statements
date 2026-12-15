"""One isolated process per engine: modules named engine/constants never collide."""
import json
import os
from pathlib import Path
import sys
from decimal import Decimal


def run(bank, input_path, output_path):
    root = Path(__file__).resolve().parent.parent / f'{bank}-statement'
    os.chdir(root)
    sys.path[0] = str(root)
    raw = json.loads(Path(input_path).read_text(encoding='utf-8'))
    if bank == 'citadele' and raw.get('country') == 'LV':
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from citadele_lv import render_to_file
        render_to_file(raw,output_path)
        return
    if bank in {'chase', 'starling'}:
        from generate_statement import load_statement_from_json
        if bank == 'chase':
            from chase.generator import ChaseStatementGenerator as Generator
        else:
            from starling.generator import StarlingStatementGenerator as Generator
        Generator().generate(load_statement_from_json(input_path), output_path)
    elif bank in {'lloyds', 'natwest'}:
        if bank == 'lloyds':
            from statement_generator import LloydsStatementGenerator as Generator
        else:
            from statement_generator import NatWestStatementGenerator as Generator
        Generator().generate_file(input_path, output_path)
    elif bank == 'citadele':
        from generator import CitadeleStatementGenerator
        CitadeleStatementGenerator().render_to_file(raw, output_path)
    elif bank in {'halifax', 'ing'}:
        from generate_statement import generate_statement
        generate_statement(raw, output_path)
    elif bank == 'hsbc':
        from generate_statement import load_data_from_json
        from engine.generator import StatementGenerator
        StatementGenerator().generate(load_data_from_json(input_path), output_path)
    elif bank == 'revolut':
        from generate_statement import generate_pdf_statement
        generate_pdf_statement(raw, output_path)
    elif bank == 'wise':
        from wise_statement.generator import create_statement_from_dict, generate_statement
        generate_statement(create_statement_from_dict(raw), output_path)
    elif bank == 'lhv':
        from engine import StatementMetadata, Transaction
        from generator import LHVStatementGenerator
        meta = raw['metadata']
        if meta.get('opening_balance') is not None:
            meta['opening_balance'] = Decimal(str(meta['opening_balance']))
        from dataclasses import fields
        keys = {field.name for field in fields(Transaction)}
        txs = [Transaction(**{**{k:v for k,v in t.items() if k in keys}, 'amount': Decimal(str(t['amount']))}) for t in raw['transactions']]
        LHVStatementGenerator().generate(StatementMetadata(**meta), txs, output_path)
    else:
        raise ValueError('Unknown engine')


if __name__ == '__main__':
    run(*sys.argv[1:])
