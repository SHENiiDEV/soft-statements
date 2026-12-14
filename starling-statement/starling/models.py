from dataclasses import dataclass, field
from decimal import Decimal
from typing import List, Optional

@dataclass
class CustomerAddress:
    recipient_name: str
    lines: List[str]

@dataclass
class AccountDetails:
    account_name: str
    iban: str
    bic: str
    sort_code: str
    account_number: str

@dataclass
class Transaction:
    date: str
    type: str
    description: str
    amount_in: Optional[Decimal] = None
    amount_out: Optional[Decimal] = None
    balance: Optional[Decimal] = None
    is_last_of_day: bool = False

@dataclass
class StatementData:
    start_date: str
    end_date: str
    customer_address: CustomerAddress
    account_details: AccountDetails
    opening_balance: Decimal
    transactions: List[Transaction] = field(default_factory=list)
    closing_balance: Decimal = Decimal("0.00")
    total_in: Decimal = Decimal("0.00")
    total_out: Decimal = Decimal("0.00")
