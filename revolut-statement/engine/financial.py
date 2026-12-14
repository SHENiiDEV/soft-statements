"""
engine/financial.py - Financial engine for Revolut statements using strict Decimal arithmetic.
"""

from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, List, Tuple, Any
from constants import CURRENCIES
from engine.models import StatementData, Transaction, BalanceSummary

def parse_decimal(val: Any) -> Optional[Decimal]:
    if val is None or val == "":
        return None
    if isinstance(val, Decimal):
        return val
    # Remove any stray spaces or currency symbols if present in string
    clean_str = str(val).replace(",", "").replace("£", "").replace("€", "").replace("$", "").strip()
    if not clean_str:
        return None
    return Decimal(clean_str).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def format_amount(amount: Optional[Decimal], currency: str = "GBP", is_balance: bool = False, is_fee: bool = False) -> str:
    """
    Format amount according to currency rules.
    Examples:
      GBP 15402.38 -> £15,402.38
      GBP -7.99 (balance) -> -£7.99
      GBP -0.22 (fee) -> -£0.22
      EUR 22.00 -> €22.00
      USD 27.18 -> $27.18
    """
    if amount is None:
        return ""
    
    curr_info = CURRENCIES.get(currency, {"symbol": currency + " "})
    sym = curr_info.get("symbol", "£")
    
    is_neg = amount < Decimal("0.00")
    abs_amt = abs(amount)
    
    # Format with 2 decimal places and thousands comma separator
    formatted_num = f"{abs_amt:,.2f}"
    
    if is_neg:
        return f"-{sym}{formatted_num}"
    else:
        return f"{sym}{formatted_num}"

def recalculate_statement_finances(stmt: StatementData) -> None:
    """
    Recalculates transaction running balances, totals, and summary data.
    """
    curr_balance = Decimal(str(stmt.opening_balance or "0.00")).quantize(Decimal("0.01"))
    total_money_out = Decimal("0.00")
    total_money_in = Decimal("0.00")
    
    for t in stmt.transactions:
        if t.money_out is not None:
            amt_out = Decimal(str(t.money_out)).quantize(Decimal("0.01"))
            total_money_out += amt_out
            curr_balance -= amt_out
            t.money_out = amt_out
            
        if t.money_in is not None:
            amt_in = Decimal(str(t.money_in)).quantize(Decimal("0.01"))
            total_money_in += amt_in
            curr_balance += amt_in
            t.money_in = amt_in
            
        t.balance = curr_balance
        
    closing_balance = curr_balance
    
    if stmt.summary is None:
        stmt.summary = BalanceSummary()
        
    stmt.summary.opening_balance = Decimal(str(stmt.opening_balance or "0.00")).quantize(Decimal("0.01"))
    stmt.summary.total_money_out = total_money_out
    stmt.summary.total_money_in = total_money_in
    stmt.summary.closing_balance = closing_balance
