"""Data models for Wise account statements."""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import List, Optional, Dict
import uuid


@dataclass
class AccountHolder:
    name: str
    address_lines: List[str] = field(default_factory=list)


@dataclass
class AccountDetails:
    currency: str = "GBP"
    account_number: Optional[str] = None
    iban: Optional[str] = None
    sort_code: Optional[str] = None
    swift_bic: Optional[str] = None
    extra_fields: Dict[str, str] = field(default_factory=dict)


@dataclass
class CompanyInfo:
    name: str = "Wise Payments Ltd."
    address_lines: List[str] = field(default_factory=lambda: [
        "1st Floor, Worship Square, 65 Clifton Street",
        "London",
        "EC2A 4JE",
        "United Kingdom"
    ])
    disclaimer_lines: List[str] = field(default_factory=lambda: [
        "Wise Payments Limited, trading as Wise, is an Authorised Electronic Money Institution under firm reference number 900507 with the UK ",
        "Financial Conduct Authority (FCA). Wise Payments Limited is registered in England and Wales with Companies House under company number ",
        "7209813. Tel: +44 (0) 203 6950 999"
    ])
    help_url: str = "wise.com/help"


@dataclass
class Transaction:
    date: str
    description: str
    incoming: Optional[Decimal] = None
    outgoing: Optional[Decimal] = None
    balance: Optional[Decimal] = None
    type: str = "custom"  # card, transfer, conversion, top_up, custom
    card_ending: Optional[str] = None
    cardholder_name: Optional[str] = None
    tx_id: Optional[str] = None
    reference: Optional[str] = None
    sub_items: Optional[List[str]] = None
    desc_lines: Optional[List[str]] = None


@dataclass
class Statement:
    metadata: "StatementMetadata"
    transactions: List[Transaction] = field(default_factory=list)


@dataclass
class StatementMetadata:
    currency: str = "GBP"
    period_start: str = ""
    period_end: str = ""
    timezone: str = "GMT+01:00"
    generated_on: str = ""
    ref_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    current_balance: Optional[Decimal] = None
    account_holder: AccountHolder = field(default_factory=lambda: AccountHolder(name=""))
    account_details: AccountDetails = field(default_factory=AccountDetails)
    company_info: CompanyInfo = field(default_factory=CompanyInfo)
