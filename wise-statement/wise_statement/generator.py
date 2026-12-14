"""High-level API for creating and generating Wise account statements."""

from decimal import Decimal
from typing import Dict, Any, List, Optional
import pymupdf

from .models import (
    Statement,
    StatementMetadata,
    AccountHolder,
    AccountDetails,
    CompanyInfo,
    Transaction,
)
from .renderer import StatementRenderer
from .engine import to_decimal


def create_statement_from_dict(data: Dict[str, Any]) -> Statement:
    """Builds a Statement object from a python dictionary."""
    meta_dict = data.get("metadata", {})
    holder_dict = meta_dict.get("account_holder", {})
    details_dict = meta_dict.get("account_details", {})
    company_dict = meta_dict.get("company_info", {})

    holder = AccountHolder(
        name=holder_dict.get("name", ""),
        address_lines=holder_dict.get("address_lines", [])
    )

    currency = meta_dict.get("currency", details_dict.get("currency", "GBP"))

    details = AccountDetails(
        currency=currency,
        account_number=details_dict.get("account_number"),
        iban=details_dict.get("iban"),
        sort_code=details_dict.get("sort_code"),
        swift_bic=details_dict.get("swift_bic"),
        extra_fields=details_dict.get("extra_fields", {})
    )

    company = CompanyInfo(
        name=company_dict.get("name", "Wise Payments Ltd."),
        address_lines=company_dict.get("address_lines", [
            "1st Floor, Worship Square, 65 Clifton Street",
            "London",
            "EC2A 4JE",
            "United Kingdom"
        ]),
        disclaimer_lines=company_dict.get("disclaimer_lines", [
            "Wise Payments Limited, trading as Wise, is an Authorised Electronic Money Institution under firm reference number 900507 with the UK ",
            "Financial Conduct Authority (FCA). Wise Payments Limited is registered in England and Wales with Companies House under company number ",
            "7209813. Tel: +44 (0) 203 6950 999"
        ]),
        help_url=company_dict.get("help_url", "wise.com/help")
    )

    metadata = StatementMetadata(
        currency=currency,
        period_start=meta_dict.get("period_start", ""),
        period_end=meta_dict.get("period_end", ""),
        timezone=meta_dict.get("timezone", "GMT+01:00"),
        generated_on=meta_dict.get("generated_on", ""),
        ref_id=meta_dict.get("ref_id") or "5a7dc1e4-97ca-4dd1-9c92-d4bb38516b81",
        current_balance=to_decimal(meta_dict.get("current_balance")),
        account_holder=holder,
        account_details=details,
        company_info=company
    )

    transactions: List[Transaction] = []
    for tx_raw in data.get("transactions", []):
        tx = Transaction(
            date=tx_raw.get("date", ""),
            description=tx_raw.get("description") or tx_raw.get("desc", ""),
            incoming=to_decimal(tx_raw.get("incoming")),
            outgoing=to_decimal(tx_raw.get("outgoing")),
            balance=to_decimal(tx_raw.get("balance")),
            type=tx_raw.get("type", "custom"),
            card_ending=tx_raw.get("card_ending"),
            cardholder_name=tx_raw.get("cardholder_name"),
            tx_id=tx_raw.get("tx_id"),
            reference=tx_raw.get("reference"),
            sub_items=tx_raw.get("sub_items"),
            desc_lines=tx_raw.get("desc_lines")
        )
        transactions.append(tx)

    return Statement(metadata=metadata, transactions=transactions)


def generate_statement(statement: Statement, output_path: str) -> str:
    """Renders a Statement to PDF and saves it to output_path."""
    renderer = StatementRenderer()
    doc = renderer.render(statement)
    doc.save(output_path)
    doc.close()
    return output_path
