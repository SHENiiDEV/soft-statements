"""
CLI Tool to generate pixel-perfect HSBC UK bank statements from JSON or Python inputs.
"""

import sys
import json
import argparse
from decimal import Decimal
import os

from engine.financial import Transaction, FinancialEngine
from engine.generator import StatementGenerator

def load_data_from_json(json_path: str):
    with open(json_path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    tx_list = []
    for t in raw.get("transactions", []):
        tx_list.append(
            Transaction(
                date=t.get("date", ""),
                type_=t.get("type", ""),
                description=t.get("description", []),
                paid_out=t.get("paid_out"),
                paid_in=t.get("paid_in"),
                balance=t.get("balance"),
                show_balance=t.get("show_balance", True)
            )
        )

    statement_data = {
        "statement_period": raw.get("statement_period", "21 August to 20 September 2025"),
        "account_type_title": raw.get("account_type_title", "Your Bank Account  details"),
        "brought_forward_date": raw.get("brought_forward_date", ""),
        "opening_balance": Decimal(str(raw.get("opening_balance", "0.00"))),
        "arranged_overdraft_limit": Decimal(str(raw["arranged_overdraft_limit"])) if "arranged_overdraft_limit" in raw and raw["arranged_overdraft_limit"] is not None else None,
        "recipient_address": raw.get("recipient_address", []),
        "account_name": raw.get("account_name", ""),
        "sortcode": raw.get("sortcode", ""),
        "account_number": raw.get("account_number", ""),
        "start_sheet_number": int(raw.get("start_sheet_number", 1)),
        "iban": raw.get("iban", ""),
        "bic": raw.get("bic", ""),
        "branch_address": raw.get("branch_address", "65 Cornmarket Street Oxford Oxfordshire OX1 3HY"),
        "contact_tel": raw.get("contact_tel", "03457 404 404"),
        "overdraft_rates_type": raw.get("overdraft_rates_type", "tiered"),
        "transactions": tx_list
    }
    return statement_data

def main():
    parser = argparse.ArgumentParser(description="Generate Pixel-Perfect HSBC UK Bank Statement PDF")
    parser.add_argument("--input", "-i", type=str, help="Path to input JSON file with statement data")
    parser.add_argument("--output", "-o", type=str, default="generated_statement.pdf", help="Output PDF filename")
    args = parser.parse_args()

    generator = StatementGenerator()

    if args.input and os.path.exists(args.input):
        data = load_data_from_json(args.input)
    else:
        # Default sample data
        print("No input JSON specified or file not found. Generating sample statement...")
        sample_json = "samples/example_statement_data.json"
        if os.path.exists(sample_json):
            data = load_data_from_json(sample_json)
        else:
            print("Error: Please provide --input <file.json>")
            sys.exit(1)

    generator.generate(data, args.output)

if __name__ == "__main__":
    main()
