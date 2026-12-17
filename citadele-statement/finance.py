"""
Financial calculation and formatting engine for Citadele Bank statements.
Uses Decimal throughout to prevent floating point inaccuracies.
"""
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Any, List

def to_decimal(val: Any) -> Decimal:
    """Safely converts input value to Decimal."""
    if val is None or val == "":
        return Decimal("0.00")
    if isinstance(val, (int, str)):
        cleaned = str(val).replace(",", "").strip()
        return Decimal(cleaned).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if isinstance(val, float):
        return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if isinstance(val, Decimal):
        return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return Decimal("0.00")

def format_amount(val: Decimal) -> str:
    """
    Formats decimal amount as standard bank string with comma thousands separator:
    e.g. 15000.00 -> '15,000.00'
    """
    return f"{val:,.2f}"

def format_currency_amount(val: Decimal, currency: str = "EUR") -> str:
    """
    Formats amount with currency suffix:
    e.g. -0.80 -> '-0.80 EUR'
    """
    return f"{val:,.2f} {currency}"

def is_commission_transaction(tx_type: str, tx_details: str = "") -> bool:
    """
    Detects if a transaction is a bank commission / fee.
    """
    t_upper = (tx_type or "").upper()
    d_upper = (tx_details or "").upper()
    fee_keywords = [
        "KOM.MOK", "KOMISIJAS MAKSA",
        "KOMISINIS",
        "MOKESTIS UŽ",
        "MOKESTIS UZ",
        "KOMISINIS ATLYGINIMAS",
        "BANKO PASLAUGŲ MOKESTIS"
    ]
    return any(k in t_upper or k in d_upper for k in fee_keywords)

def calculate_financial_summary(transactions: List[Dict[str, Any]], opening_balance: Any, currency: str = "EUR") -> Dict[str, Any]:
    """
    Calculates exact turnover, closing balance, fees, and net payments.
    """
    opening_bal = to_decimal(opening_balance)
    total_debit = Decimal("0.00")
    total_credit = Decimal("0.00")
    total_fee = Decimal("0.00")
    
    for tx in transactions:
        deb = to_decimal(tx.get("deb") or tx.get("debit"))
        kred = to_decimal(tx.get("kred") or tx.get("credit"))
        
        # If single 'amount' field was given instead of debit/credit
        if "amount" in tx and not tx.get("deb") and not tx.get("kred"):
            amt = to_decimal(tx["amount"])
            if amt < 0:
                deb = abs(amt)
            else:
                kred = amt
                
        total_debit += deb
        total_credit += kred
        
        # Check fee
        is_fee = tx.get("is_fee")
        if is_fee is None:
            tx_type = tx.get("type", "")
            if isinstance(tx_type, list):
                tx_type = " ".join(tx_type)
            tx_details = tx.get("details", "")
            if isinstance(tx_details, list):
                tx_details = " ".join(tx_details)
            is_fee = is_commission_transaction(tx_type, tx_details)
            
        if is_fee and deb > 0:
            total_fee += deb

    closing_bal = opening_bal + total_credit - total_debit
    
    # In Citadele statements:
    # "Bendra įvykdytų mokėjimų suma be komisinių mokesčių"
    # represents the net balance change with minus sign: e.g. -12,397.70 EUR
    net_payments_val = -closing_bal
    fee_val = -total_fee           # represented as negative in Citadele statement

    return {
        "currency": currency,
        "opening_balance": opening_bal,
        "opening_balance_str": format_amount(opening_bal),
        "debit_turnover": total_debit,
        "debit_turnover_str": format_amount(total_debit),
        "credit_turnover": total_credit,
        "credit_turnover_str": format_amount(total_credit),
        "closing_balance": closing_bal,
        "closing_balance_str": format_amount(closing_bal),
        "fee_total": fee_val,
        "fee_total_str": format_currency_amount(fee_val, currency),
        "net_payments": net_payments_val,
        "net_payments_str": format_currency_amount(net_payments_val, currency)
    }
