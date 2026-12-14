#!/usr/bin/env python3
"""
Generate Pixel-Perfect Chase Bank Statement PDF from JSON data.
"""

import sys
import os
import json
import argparse
from decimal import Decimal
from typing import Optional

from chase.models import StatementData, CustomerAddress, AccountDetails, Transaction
from chase.generator import ChaseStatementGenerator
from chase.engine import process_financials


def load_statement_from_json(json_path: str, currency_override: Optional[str] = None) -> StatementData:
    with open(json_path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    sym = raw.get("currency", {}).get("symbol", "£")
    code = raw.get("currency", {}).get("code", "GBP")

    if currency_override:
        code = currency_override.upper()
        if code == "EUR":
            sym = "€"
        elif code in ["USD", "AUD", "CAD"]:
            sym = "$"
        elif code == "GBP":
            sym = "£"

    # Support address lines as list or string
    addr_lines = raw["customer_address"].get("lines", [])
    if isinstance(addr_lines, str):
        addr_lines = addr_lines.split("\n")

    return StatementData(
        account_holder=raw.get("account_holder", raw["recipient_name"].split()[0]),
        recipient_name=raw["recipient_name"],
        customer_address=CustomerAddress(
            recipient_name=raw["customer_address"]["recipient_name"],
            lines=addr_lines
        ),
        account_details=AccountDetails(
            account_name=raw["account_details"].get("account_name", f"{raw['recipient_name'].split()[0]}'s Account"),
            account_number=raw["account_details"]["account_number"],
            sort_code=raw["account_details"]["sort_code"]
        ),
        period=raw["period"],
        currency_symbol=sym,
        currency_code=code,
        interest_rate_aer=raw.get("interest_rate_aer", "0%"),
        opening_balance=Decimal(str(raw["summary"]["opening_balance"])),
        transactions=[
            Transaction(
                date=t["date"],
                description=t["description"],
                type=t.get("type", "Purchase"),
                amount=Decimal(str(t["amount"])),
                is_mandatory=t.get("is_mandatory", False)
            )
            for t in raw["transactions"]
        ]
    )


def main():
    parser = argparse.ArgumentParser(description="Generate Pixel-Perfect Chase Bank Statement PDF")
    parser.add_argument("--data", default="data/sample_chase_jul2026.json", help="Path to input JSON statement data")
    parser.add_argument("--output", default="generated_chase_jul2026.pdf", help="Output PDF file path")
    parser.add_argument("--currency", default=None, help="Optional currency override (GBP, EUR, USD)")
    args = parser.parse_args()

    statement_data = load_statement_from_json(args.data, currency_override=args.currency)
    generator = ChaseStatementGenerator()
    generator.generate(statement_data, args.output)
    print(f"Successfully generated Chase Bank Statement: {args.output}")


if __name__ == "__main__":
    main()
