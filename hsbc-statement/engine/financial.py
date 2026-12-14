from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional, Dict, Any

class Transaction:
    def __init__(
        self,
        date: str,
        type_: str,
        description: List[str] | str,
        paid_out: Optional[Decimal | float | str] = None,
        paid_in: Optional[Decimal | float | str] = None,
        balance: Optional[Decimal | float | str] = None,
        show_balance: bool = True
    ):
        self.date = date
        self.type = type_
        if isinstance(description, str):
            self.description = [description]
        else:
            self.description = list(description)
        
        self.paid_out = Decimal(str(paid_out)).quantize(Decimal("0.01")) if paid_out is not None and str(paid_out).strip() else None
        self.paid_in = Decimal(str(paid_in)).quantize(Decimal("0.01")) if paid_in is not None and str(paid_in).strip() else None
        
        if balance is not None and str(balance).strip():
            self.balance = Decimal(str(balance)).quantize(Decimal("0.01"))
        else:
            self.balance = None
            
        self.show_balance = show_balance
        self.is_od = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "date": self.date,
            "type": self.type,
            "description": self.description,
            "paid_out": f"{self.paid_out:.2f}" if self.paid_out is not None else None,
            "paid_in": f"{self.paid_in:.2f}" if self.paid_in is not None else None,
            "balance": f"{self.balance:.2f}" if self.balance is not None else None,
            "is_od": self.is_od,
            "show_balance": self.show_balance,
        }


class FinancialEngine:
    @staticmethod
    def calculate_statement(
        opening_balance: Decimal | float | str,
        transactions: List[Transaction]
    ) -> Dict[str, Any]:
        """
        Calculates all running balances, overdraft flags, and summary figures
        with strict Decimal arithmetic.
        """
        curr = Decimal(str(opening_balance)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_in = Decimal("0.00")
        total_out = Decimal("0.00")

        for t in transactions:
            if t.paid_in is not None:
                curr += t.paid_in
                total_in += t.paid_in
            if t.paid_out is not None:
                curr -= t.paid_out
                total_out += t.paid_out
            
            # Record balance
            if t.balance is None:
                t.balance = abs(curr)
                t.is_od = (curr < Decimal("0.00"))
            else:
                # If pre-set, determine overdraft
                t.is_od = (curr < Decimal("0.00"))

        closing_balance = curr

        return {
            "opening_balance": Decimal(str(opening_balance)).quantize(Decimal("0.01")),
            "closing_balance": abs(closing_balance),
            "closing_is_od": (closing_balance < Decimal("0.00")),
            "total_paid_in": total_in,
            "total_paid_out": total_out,
            "transactions": transactions,
        }
