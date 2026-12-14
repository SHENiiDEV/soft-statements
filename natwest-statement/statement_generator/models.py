"""
Data models and financial reconciliation for NatWest Bank Statement Generator.
Uses Decimal for precision money arithmetic.
"""

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional, Union, Dict, Any

def to_decimal(val: Optional[Union[float, int, str, Decimal]]) -> Optional[Decimal]:
    if val is None or val == "":
        return None
    if isinstance(val, Decimal):
        return val
    s = str(val).replace('£', '').replace(',', '').replace('OD', '').strip()
    if not s:
        return None
    return Decimal(s).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def format_money(val: Optional[Decimal], with_commas: bool = True) -> str:
    if val is None:
        return ""
    if with_commas:
        return f"{val:,.2f}"
    return f"{val:.2f}"

@dataclass
class Transaction:
    date: Optional[str] = None
    description: str = ""
    paid_in: Optional[Decimal] = None
    withdrawn: Optional[Decimal] = None
    balance: Optional[Decimal] = None
    is_od: bool = False
    is_brought_forward: bool = False

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Transaction":
        return cls(
            date=d.get("date"),
            description=d.get("description", ""),
            paid_in=to_decimal(d.get("paid_in")),
            withdrawn=to_decimal(d.get("withdrawn")),
            balance=to_decimal(d.get("balance")),
            is_od=bool(d.get("is_od", False)),
            is_brought_forward=bool(d.get("is_brought_forward", False))
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "date": self.date,
            "description": self.description,
            "paid_in": float(self.paid_in) if self.paid_in is not None else None,
            "withdrawn": float(self.withdrawn) if self.withdrawn is not None else None,
            "balance": float(self.balance) if self.balance is not None else None,
            "is_od": self.is_od,
            "is_brought_forward": self.is_brought_forward
        }

@dataclass
class MandatoryTransaction:
    amount: Decimal
    direction: str  # "paid_in" or "withdrawn"
    description: str
    date: Optional[str] = None
    memo: Optional[str] = None
    position: str = "end"  # "start", "end", "match_date"

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "MandatoryTransaction":
        amt = to_decimal(d.get("amount", 0.0)) or Decimal("0.00")
        desc = d.get("description", "")
        memo = d.get("memo")
        if memo and memo not in desc:
            desc = f"{desc}\n{memo}"
        return cls(
            amount=amt,
            direction=d.get("direction", "withdrawn").lower(),
            description=desc,
            date=d.get("date"),
            memo=memo,
            position=d.get("position", "end")
        )

@dataclass
class StatementInfo:
    account_name: str = "TEST EXAMPLE"
    account_number: str = "00000000"
    sort_code: str = "00-00-00"
    address_lines: List[str] = field(default_factory=lambda: [
        "TEST EXAMPLE",
        "1 EXAMPLE STREET",
        "TEST CITY",
        "EXAMPLE COUNTY",
        "AA1 1AA"
    ])
    account_type: str = "Select Account"
    statement_date: str = "20 FEB 2026"
    period_covered: str = "23 JAN 2026 to 20 FEB 2026"
    previous_balance: Decimal = Decimal("276.00")
    previous_balance_od: bool = False
    paid_in: Optional[Decimal] = None
    withdrawn: Optional[Decimal] = None
    new_balance: Optional[Decimal] = None
    new_balance_od: bool = False
    bic: str = "NWBKGB2L"
    iban: str = "GB00DEMO00000000000000"
    banner_type: str = "fscs_120k"  # "fscs_120k", "welcome", "custom"
    banner_lines: List[str] = field(default_factory=list)
    branch_address: str = "Morpeth Branch, 4 Bridge Street, Morpeth, Northumberland, NE61 1NG."
    version_code: str = "RETSTMT - V26.1 04/02/26"
    legal_entity_line1: str = "National Westminster Bank Plc. Registered in England and Wales No. 929027. Registered Office: 250 Bishopsgate, London EC2M 4AA. Authorised by the Prudential Regulation"
    legal_entity_line2: str = "Authority and regulated by the Financial Conduct Authority and the Prudential Regulation Authority. Financial Services Firm Reference Number 121878."
    overdraft_limit: str = "£0"
    overdraft_rate: str = "UNARRANGED 33.75%"
    interest_nar: str = "33.75% NAR"
    interest_ear: str = "39.49% EAR"

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "StatementInfo":
        prev_bal = to_decimal(d.get("previous_balance", "0.00")) or Decimal("0.00")
        paid_in = to_decimal(d.get("paid_in"))
        withdrawn = to_decimal(d.get("withdrawn"))
        new_bal = to_decimal(d.get("new_balance"))
        
        return cls(
            account_name=d.get("account_name", "TEST EXAMPLE"),
            account_number=d.get("account_number", "00000000"),
            sort_code=d.get("sort_code", "00-00-00"),
            address_lines=d.get("address_lines", [
                "TEST EXAMPLE",
                "1 EXAMPLE STREET",
                "TEST CITY",
                "EXAMPLE COUNTY",
                "AA1 1AA"
            ]),
            account_type=d.get("account_type", "Select Account"),
            statement_date=d.get("statement_date", "20 FEB 2026"),
            period_covered=d.get("period_covered", "23 JAN 2026 to 20 FEB 2026"),
            previous_balance=prev_bal,
            previous_balance_od=bool(d.get("previous_balance_od", False)),
            paid_in=paid_in,
            withdrawn=withdrawn,
            new_balance=new_bal,
            new_balance_od=bool(d.get("new_balance_od", False)),
            bic=d.get("bic", "NWBKGB2L"),
            iban=d.get("iban", "GB00DEMO00000000000000"),
            banner_type=d.get("banner_type", "fscs_120k"),
            banner_lines=d.get("banner_lines", []),
            branch_address=d.get("branch_address", "Morpeth Branch, 4 Bridge Street, Morpeth, Northumberland, NE61 1NG."),
            version_code=d.get("version_code", "RETSTMT - V26.1 04/02/26"),
            overdraft_limit=d.get("overdraft_limit", "£0"),
            overdraft_rate=d.get("overdraft_rate", "UNARRANGED 33.75%"),
            interest_nar=d.get("interest_nar", "33.75% NAR"),
            interest_ear=d.get("interest_ear", "39.49% EAR")
        )

@dataclass
class Statement:
    statement_info: StatementInfo
    transactions: List[Transaction] = field(default_factory=list)
    mandatory_transactions: List[MandatoryTransaction] = field(default_factory=list)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Statement":
        info = StatementInfo.from_dict(d.get("statement_info", {}))
        txns = [Transaction.from_dict(t) for t in d.get("transactions", [])]
        mandatory = [MandatoryTransaction.from_dict(m) for m in d.get("mandatory_transactions", [])]
        stmt = cls(statement_info=info, transactions=txns, mandatory_transactions=mandatory)
        stmt.reconcile()
        return stmt

    def reconcile(self) -> None:
        """
        Applies mandatory transactions, calculates running balance,
        and computes total Paid In, Withdrawn, and New Balance.
        """
        # Apply mandatory transactions if present
        for m in self.mandatory_transactions:
            # Check if this mandatory transaction is already present
            found = False
            for t in self.transactions:
                if (m.direction == "paid_in" and t.paid_in == m.amount) or \
                   (m.direction == "withdrawn" and t.withdrawn == m.amount):
                    if m.description.strip().lower() in t.description.strip().lower():
                        found = True
                        break
            if not found:
                new_t = Transaction(
                    date=m.date,
                    description=m.description,
                    paid_in=m.amount if m.direction == "paid_in" else None,
                    withdrawn=m.amount if m.direction == "withdrawn" else None
                )
                if m.position == "start":
                    # insert after brought forward if exists
                    idx = 1 if (self.transactions and self.transactions[0].is_brought_forward) else 0
                    self.transactions.insert(idx, new_t)
                else:
                    self.transactions.append(new_t)

        # Check / create Brought forward initial row
        if not self.transactions or not self.transactions[0].is_brought_forward:
            start_date = self.statement_info.period_covered.split(" to ")[0].strip()
            bf_row = Transaction(
                date=start_date,
                description="BROUGHT FORWARD",
                balance=self.statement_info.previous_balance,
                is_od=self.statement_info.previous_balance_od,
                is_brought_forward=True
            )
            self.transactions.insert(0, bf_row)

        # Calculate running balances and totals
        # Current signed balance (negative if overdrawn)
        curr_signed = -self.statement_info.previous_balance if self.statement_info.previous_balance_od else self.statement_info.previous_balance
        
        total_paid_in = Decimal("0.00")
        total_withdrawn = Decimal("0.00")

        for idx, t in enumerate(self.transactions):
            if idx == 0 and t.is_brought_forward:
                t.balance = abs(curr_signed)
                t.is_od = (curr_signed < Decimal("0.00"))
                continue

            if t.paid_in is not None:
                total_paid_in += t.paid_in
                curr_signed += t.paid_in
            if t.withdrawn is not None:
                total_withdrawn += t.withdrawn
                curr_signed -= t.withdrawn

            # If balance was not explicitly set or needs auto-sync:
            if t.balance is None:
                t.balance = abs(curr_signed)
                t.is_od = (curr_signed < Decimal("0.00"))
            else:
                # keep user provided or set is_od if signed < 0
                if t.is_od is None:
                    t.is_od = (curr_signed < Decimal("0.00"))

        # Update summary totals if not explicitly given
        if self.statement_info.paid_in is None:
            self.statement_info.paid_in = total_paid_in
        if self.statement_info.withdrawn is None:
            self.statement_info.withdrawn = total_withdrawn
        if self.statement_info.new_balance is None:
            self.statement_info.new_balance = abs(curr_signed)
            self.statement_info.new_balance_od = (curr_signed < Decimal("0.00"))
