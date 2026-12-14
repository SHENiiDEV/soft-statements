"""
Data models and financial calculation engine for Lloyds statement generator.
Uses strict Decimal calculations to eliminate floating point rounding errors.
"""

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional, Dict, Any

def parse_decimal(val: Any) -> Optional[Decimal]:
    if val is None or val == "":
        return None
    if isinstance(val, Decimal):
        return val
    s = str(val).replace("£", "").replace(",", "").strip()
    if not s:
        return None
    try:
        return Decimal(s)
    except Exception:
        return None

def format_money(val: Optional[Decimal], include_pound: bool = False, show_zero: bool = True) -> str:
    if val is None:
        return ""
    if val == 0 and not show_zero:
        return ""
    formatted = f"{val:,.2f}"
    if include_pound:
        return f"£{formatted}"
    return formatted

@dataclass
class CustomerInfo:
    name: str = ""
    address_lines: List[str] = field(default_factory=list)

@dataclass
class AccountInfo:
    account_type: str = "CLASSIC"
    sort_code: str = ""
    account_number: str = ""

@dataclass
class StatementInfo:
    statement_date: str = ""
    period_from: str = ""
    period_to: str = ""

@dataclass
class SummaryInfo:
    money_in: Optional[Decimal] = None
    money_out: Optional[Decimal] = None
    balance_start: Optional[Decimal] = None
    balance_start_date: str = ""
    balance_end: Optional[Decimal] = None
    balance_end_date: str = ""

@dataclass
class Transaction:
    date: str = ""
    description: str = ""
    type: str = ""
    money_in: Optional[Decimal] = None
    money_out: Optional[Decimal] = None
    balance: Optional[Decimal] = None
    is_od: bool = False

@dataclass
class Statement:
    customer: CustomerInfo = field(default_factory=CustomerInfo)
    account: AccountInfo = field(default_factory=AccountInfo)
    statement_info: StatementInfo = field(default_factory=StatementInfo)
    summary: SummaryInfo = field(default_factory=SummaryInfo)
    transactions: List[Transaction] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Statement":
        cust_data = data.get("customer", {})
        customer = CustomerInfo(
            name=cust_data.get("name", ""),
            address_lines=cust_data.get("address_lines", [])
        )

        acc_data = data.get("account", {})
        account = AccountInfo(
            account_type=acc_data.get("account_type", "CLASSIC"),
            sort_code=acc_data.get("sort_code", ""),
            account_number=acc_data.get("account_number", "")
        )

        stmt_info_data = data.get("statement_info", {})
        stmt_info = StatementInfo(
            statement_date=stmt_info_data.get("statement_date", ""),
            period_from=stmt_info_data.get("period_from", ""),
            period_to=stmt_info_data.get("period_to", "")
        )

        sum_data = data.get("summary", {})
        summary = SummaryInfo(
            money_in=parse_decimal(sum_data.get("money_in")),
            money_out=parse_decimal(sum_data.get("money_out")),
            balance_start=parse_decimal(sum_data.get("balance_start")),
            balance_start_date=sum_data.get("balance_start_date", ""),
            balance_end=parse_decimal(sum_data.get("balance_end")),
            balance_end_date=sum_data.get("balance_end_date", "")
        )

        tx_list = []
        raw_txs = data.get("transactions", [])
        
        # Financial Engine: Calculate running balance and totals if not provided or to verify
        running_bal = summary.balance_start or Decimal("0.00")
        calc_total_in = Decimal("0.00")
        calc_total_out = Decimal("0.00")

        for tx in raw_txs:
            m_in = parse_decimal(tx.get("money_in"))
            m_out = parse_decimal(tx.get("money_out"))
            bal = parse_decimal(tx.get("balance"))

            if m_in is not None:
                calc_total_in += m_in
                running_bal += m_in
            if m_out is not None:
                calc_total_out += m_out
                running_bal -= m_out

            if bal is None:
                bal = running_bal

            is_od = running_bal < Decimal("0.00")

            tx_list.append(Transaction(
                date=tx.get("date", ""),
                description=tx.get("description", ""),
                type=tx.get("type", ""),
                money_in=m_in,
                money_out=m_out,
                balance=bal,
                is_od=is_od
            ))

        if summary.money_in is None and calc_total_in > 0:
            summary.money_in = calc_total_in
        if summary.money_out is None and calc_total_out > 0:
            summary.money_out = calc_total_out
        if summary.balance_end is None and raw_txs:
            summary.balance_end = running_bal

        return cls(
            customer=customer,
            account=account,
            statement_info=stmt_info,
            summary=summary,
            transactions=tx_list
        )
