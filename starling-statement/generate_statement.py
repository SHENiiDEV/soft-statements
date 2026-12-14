#!/usr/bin/env python3
import sys
import json
import argparse
from decimal import Decimal
from starling.models import StatementData, CustomerAddress, AccountDetails, Transaction
from starling.generator import StarlingStatementGenerator

def load_statement_from_json(json_path: str) -> StatementData:
    with open(json_path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    return StatementData(
        start_date=raw["start_date"],
        end_date=raw["end_date"],
        customer_address=CustomerAddress(
            recipient_name=raw["customer_address"]["recipient_name"],
            lines=raw["customer_address"]["lines"]
        ),
        account_details=AccountDetails(
            account_name=raw["account_details"]["account_name"],
            iban=raw["account_details"]["iban"],
            bic=raw["account_details"]["bic"],
            sort_code=raw["account_details"]["sort_code"],
            account_number=raw["account_details"]["account_number"]
        ),
        opening_balance=Decimal(str(raw["opening_balance"])),
        transactions=[
            Transaction(
                date=t["date"],
                type=t["type"],
                description=t["description"],
                amount_in=Decimal(str(t["amount_in"])) if "amount_in" in t and t["amount_in"] is not None else None,
                amount_out=Decimal(str(t["amount_out"])) if "amount_out" in t and t["amount_out"] is not None else None,
            )
            for t in raw["transactions"]
        ]
    )

def main():
    parser = argparse.ArgumentParser(description="Generate Pixel-Perfect Starling Bank Statement")
    parser.add_argument("--data", default="data/sample_statement_data.json", help="Path to input JSON data")
    parser.add_argument("--output", default="generated_starling.pdf", help="Output PDF path")
    args = parser.parse_args()

    statement = load_statement_from_json(args.data)
    generator = StarlingStatementGenerator()
    generator.generate(statement, args.output)

if __name__ == "__main__":
    main()
