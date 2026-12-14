"""
engine/models.py - Data classes and structures for Revolut statements.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from decimal import Decimal

@dataclass
class TransactionSubline:
    text: str
    font_size: float = 4.50
    # Optional secondary right/center text (e.g. converted currency amounts)
    secondary_text: Optional[str] = None
    secondary_col: Optional[str] = None  # 'money_out' or 'money_in'

@dataclass
class Transaction:
    date: str
    description: str
    money_out: Optional[Decimal] = None
    money_in: Optional[Decimal] = None
    balance: Optional[Decimal] = None
    
    # Sublines under description
    sublines: List[TransactionSubline] = field(default_factory=list)
    
    # Optional raw metadata for automatic subline construction
    reference: Optional[str] = None
    counterparty: Optional[str] = None
    card_last4: Optional[str] = None
    card_full_masked: Optional[str] = None
    fee: Optional[Decimal] = None
    foreign_amount: Optional[Decimal] = None
    foreign_currency: Optional[str] = None
    fx_rate: Optional[Decimal] = None
    ecb_rate: Optional[Decimal] = None
    auth_code: Optional[str] = None

@dataclass
class PendingItem:
    start_date: str
    description: str
    money_out: Optional[Decimal] = None
    money_in: Optional[Decimal] = None
    sublines: List[TransactionSubline] = field(default_factory=list)

@dataclass
class RevertedItem:
    start_date: str
    description: str
    money_out: Optional[Decimal] = None
    money_in: Optional[Decimal] = None
    sublines: List[TransactionSubline] = field(default_factory=list)

@dataclass
class CustomerDetails:
    name: str
    address_lines: List[str]
    iban: Optional[str] = None
    bic: Optional[str] = None
    sort_code: Optional[str] = None
    account_number: Optional[str] = None

@dataclass
class BalanceSummary:
    product_name: str = "Account (E-Money)"
    product_subline: str = "Where your transactions are remitted"
    opening_balance: Decimal = Decimal("0.00")
    total_money_out: Decimal = Decimal("0.00")
    total_money_in: Decimal = Decimal("0.00")
    closing_balance: Decimal = Decimal("0.00")

@dataclass
class StatementData:
    customer: CustomerDetails
    currency: str = "GBP"
    generated_date: str = "16 Apr 2026"
    start_date: str = "29 December 2023"
    end_date: str = "16 April 2026"
    
    opening_balance: Decimal = Decimal("0.00")
    summary: Optional[BalanceSummary] = None
    
    pending_items: List[PendingItem] = field(default_factory=list)
    transactions: List[Transaction] = field(default_factory=list)
    reverted_items: List[RevertedItem] = field(default_factory=list)
    
    # Custom entity overrides if needed
    entity_name: Optional[str] = None
    copyright_year: str = "2026"
