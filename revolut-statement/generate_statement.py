"""
generate_statement.py - Command-line interface and entry point for generating Revolut bank statements.
"""

import sys
import os
import json
import argparse
from decimal import Decimal
from typing import Dict, Any

from engine.models import (
    StatementData,
    CustomerDetails,
    BalanceSummary,
    Transaction,
    TransactionSubline,
    PendingItem,
    RevertedItem
)
from engine.financial import parse_decimal, recalculate_statement_finances
from engine.pdf_builder import RevolutPDFBuilder

def parse_subline(s_data: Dict[str, Any]) -> TransactionSubline:
    return TransactionSubline(
        text=s_data.get("text", ""),
        font_size=float(s_data.get("font_size", 4.50)),
        secondary_text=s_data.get("secondary_text"),
        secondary_col=s_data.get("secondary_col")
    )

def parse_transaction(t_data: Dict[str, Any]) -> Transaction:
    sublines = [parse_subline(s) for s in t_data.get("sublines", [])]
    return Transaction(
        date=t_data["date"],
        description=t_data["description"],
        money_out=parse_decimal(t_data.get("money_out")),
        money_in=parse_decimal(t_data.get("money_in")),
        balance=parse_decimal(t_data.get("balance")),
        sublines=sublines
    )

def parse_pending_item(p_data: Dict[str, Any]) -> PendingItem:
    sublines = [parse_subline(s) for s in p_data.get("sublines", [])]
    return PendingItem(
        start_date=p_data["start_date"],
        description=p_data["description"],
        money_out=parse_decimal(p_data.get("money_out")),
        money_in=parse_decimal(p_data.get("money_in")),
        sublines=sublines
    )

def parse_reverted_item(r_data: Dict[str, Any]) -> RevertedItem:
    sublines = [parse_subline(s) for s in r_data.get("sublines", [])]
    return RevertedItem(
        start_date=r_data["start_date"],
        description=r_data["description"],
        money_out=parse_decimal(r_data.get("money_out")),
        money_in=parse_decimal(r_data.get("money_in")),
        sublines=sublines
    )

def load_statement_from_json(json_path_or_dict) -> StatementData:
    if isinstance(json_path_or_dict, str):
        with open(json_path_or_dict, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = json_path_or_dict
        
    cust_data = data["customer"]
    customer = CustomerDetails(
        name=cust_data["name"],
        address_lines=cust_data.get("address_lines", []),
        iban=cust_data.get("iban"),
        bic=cust_data.get("bic"),
        sort_code=cust_data.get("sort_code"),
        account_number=cust_data.get("account_number")
    )
    
    summary_data = data.get("summary")
    summary = None
    if summary_data:
        summary = BalanceSummary(
            product_name=summary_data.get("product_name", "Account (E-Money)"),
            product_subline=summary_data.get("product_subline", "Where your transactions are remitted"),
            opening_balance=parse_decimal(summary_data.get("opening_balance")) or Decimal("0.00"),
            total_money_out=parse_decimal(summary_data.get("total_money_out")) or Decimal("0.00"),
            total_money_in=parse_decimal(summary_data.get("total_money_in")) or Decimal("0.00"),
            closing_balance=parse_decimal(summary_data.get("closing_balance")) or Decimal("0.00")
        )
        
    transactions = [parse_transaction(t) for t in data.get("transactions", [])]
    pending_items = [parse_pending_item(p) for p in data.get("pending_items", [])]
    reverted_items = [parse_reverted_item(r) for r in data.get("reverted_items", [])]
    
    stmt = StatementData(
        customer=customer,
        currency=data.get("currency", "GBP"),
        generated_date=data.get("generated_date", "16 Apr 2026"),
        start_date=data.get("start_date", "29 December 2023"),
        end_date=data.get("end_date", "16 April 2026"),
        opening_balance=parse_decimal(data.get("opening_balance")) or Decimal("0.00"),
        summary=summary,
        pending_items=pending_items,
        transactions=transactions,
        reverted_items=reverted_items,
        entity_name=data.get("entity_name"),
        copyright_year=data.get("copyright_year", "2026")
    )
    
    # Recalculate balances and summary totals if requested or missing
    recalculate_statement_finances(stmt)
    return stmt

def generate_pdf_statement(data_source, output_pdf_path: str) -> str:
    stmt = load_statement_from_json(data_source)
    builder = RevolutPDFBuilder(stmt)
    builder.build(output_pdf_path)
    print(f"Successfully generated Revolut Statement: {output_pdf_path}")
    return output_pdf_path

def main():
    parser = argparse.ArgumentParser(description="Generate Pixel-Perfect Revolut Bank Statement")
    parser.add_argument("--input", "-i", default="samples/rachel_statement_data.json", help="Path to JSON statement data")
    parser.add_argument("--output", "-o", default="generated_revolut_statement.pdf", help="Output PDF path")
    args = parser.parse_args()
    
    generate_pdf_statement(args.input, args.output)

if __name__ == "__main__":
    main()
