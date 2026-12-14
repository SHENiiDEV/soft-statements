"""
Data models for Chase Bank Statement Generator.
"""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import List, Optional


@dataclass
class Transaction:
    date: str
    description: str
    type: str  # "Purchase", "Payment", "Transfer", "Cash withdrawal", etc.
    amount: Decimal  # Positive for credit, negative for debit
    balance: Optional[Decimal] = None
    is_mandatory: bool = False


@dataclass
class CustomerAddress:
    recipient_name: str
    lines: List[str]


@dataclass
class AccountDetails:
    account_name: str
    account_number: str
    sort_code: str


@dataclass
class StatementSummary:
    opening_balance: Decimal
    money_in: Decimal
    money_out: Decimal
    closing_balance: Decimal


@dataclass
class StatementData:
    account_holder: str
    recipient_name: str
    customer_address: CustomerAddress
    account_details: AccountDetails
    period: str
    opening_balance: Decimal
    transactions: List[Transaction] = field(default_factory=list)
    currency_symbol: str = "£"
    currency_code: str = "GBP"
    interest_rate_aer: str = "0%"
    summary: Optional[StatementSummary] = None
