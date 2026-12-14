#!/usr/bin/env python3
"""
ING Bank Romania Statement Generator (Pixel-Perfect)
Reverse-engineered according to the 6-stage methodology.
"""

import argparse
import json
import os
import sys
from decimal import Decimal

from engine import Transaction, FinancialEngine, LayoutEngine
from generator import StatementGenerator
from verify_diff import compare_pages


def load_input_data(json_path: str):
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


def generate_statement(
    input_data: dict,
    output_pdf_path: str,
    template_pdf_path: str = "samples/ing_statement_sample.pdf",
    recalc_summary: bool = True
) -> str:
    account_info = input_data.get("account_info", {})
    raw_summary = input_data.get("summary", {})
    raw_txs = input_data.get("transactions", [])

    transactions = [
        Transaction(
            date=t.get("date", ""),
            reference=t.get("reference", ""),
            beneficiary_lines=t.get("beneficiary_lines", []),
            details_lines=t.get("details_lines", []),
            amount=t.get("amount", "0.00")
        )
        for t in raw_txs
    ]

    # Recalculate summary if needed or use provided
    if recalc_summary or not raw_summary.get("sold_final"):
        sold_init = Decimal(str(raw_summary.get("sold_initial", "0.00")).replace(",", ""))
        data_start = raw_summary.get("data_start", transactions[0].date if transactions else "")
        data_end = raw_summary.get("data_end", transactions[-1].date if transactions else "")
        summary = FinancialEngine.calculate_summary(
            sold_initial=sold_init,
            transactions=transactions,
            data_start=data_start,
            data_end=data_end
        )
    else:
        summary = raw_summary

    generator = StatementGenerator(template_pdf_path)
    out_file = generator.generate(
        account_info=account_info,
        summary=summary,
        transactions=transactions,
        output_pdf_path=output_pdf_path
    )
    return out_file


def main():
    parser = argparse.ArgumentParser(description="Generate Pixel-Perfect ING Bank Statements")
    parser.add_argument("--input", "-i", default="samples/sample_extracted_data.json", help="Path to input JSON data")
    parser.add_argument("--output", "-o", default="output_statement.pdf", help="Output PDF path")
    parser.add_argument("--template", "-t", default="samples/ing_statement_sample.pdf", help="Template PDF path")
    parser.add_argument("--verify", "-v", action="store_true", help="Run pixel comparison against template")
    parser.add_argument("--verify-pages", nargs="+", type=int, default=[1, 2, 23], help="Pages to verify (1-based)")

    args = parser.parse_args()

    if not os.path.exists(args.input):
        print(f"Error: input file {args.input} not found.")
        sys.exit(1)

    print(f"Loading data from {args.input}...")
    data = load_input_data(args.input)

    print(f"Generating statement to {args.output}...")
    out_path = generate_statement(
        input_data=data,
        output_pdf_path=args.output,
        template_pdf_path=args.template
    )
    print(f"Statement generated successfully: {out_path}")

    if args.verify:
        print("\n--- Running Pixel-Perfect Verification ---")
        for p in args.verify_pages:
            compare_pages(args.template, args.output, page_idx=p-1)


if __name__ == "__main__":
    main()
