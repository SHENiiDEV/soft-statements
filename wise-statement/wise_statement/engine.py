"""Financial computation engine using strict Decimal arithmetic."""

from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional, Union
from .models import Transaction, StatementMetadata

TWO_PLACES = Decimal("0.01")


def to_decimal(val: Optional[Union[Decimal, float, str, int]]) -> Optional[Decimal]:
    """Converts a numeric value to Decimal safely with 2 decimal places."""
    if val is None or val == "":
        return None
    if isinstance(val, Decimal):
        return val.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    # clean string if needed (e.g. remove commas)
    s = str(val).replace(",", "").strip()
    return Decimal(s).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def format_amount(val: Optional[Decimal], is_outgoing: bool = False) -> str:
    """Formats Decimal as financial string e.g. '1,234.56' or '-10.39'."""
    if val is None:
        return ""
    d = val.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    if is_outgoing:
        abs_d = abs(d)
        return f"-{abs_d:,.2f}"
    return f"{d:,.2f}"


def build_subline_items(tx: Transaction) -> List[str]:
    """Builds standard Wise subline components for a transaction."""
    if tx.sub_items:
        return tx.sub_items

    items = [tx.date]
    if tx.card_ending:
        items.append(f"Card ending in {tx.card_ending}")
    if tx.cardholder_name:
        items.append(tx.cardholder_name)
    if tx.tx_id:
        items.append(f"Transaction: {tx.tx_id}")
    if tx.reference:
        items.append(f"Reference: {tx.reference}")
    return items


def calculate_running_balances(
    transactions: List[Transaction],
    starting_balance: Optional[Decimal] = None,
    ending_balance: Optional[Decimal] = None,
    is_reverse_chronological: bool = True
) -> Decimal:
    """
    Computes exact running balance for all transactions using Decimal.
    Returns the final current balance (latest date balance).
    """
    # Normalize all amounts
    for tx in transactions:
        if tx.incoming is not None:
            tx.incoming = to_decimal(tx.incoming)
        if tx.outgoing is not None:
            tx.outgoing = to_decimal(tx.outgoing)
        if tx.balance is not None:
            tx.balance = to_decimal(tx.balance)

    # If all transactions already have balances, simply return latest balance
    if transactions and all(tx.balance is not None for tx in transactions):
        return transactions[0].balance if is_reverse_chronological else transactions[-1].balance

    # Work in chronological order (oldest first)
    chronological_txs = list(reversed(transactions)) if is_reverse_chronological else list(transactions)

    if starting_balance is not None:
        curr = to_decimal(starting_balance)
        for tx in chronological_txs:
            if tx.incoming is not None:
                curr += tx.incoming
            if tx.outgoing is not None:
                curr -= abs(tx.outgoing)
            tx.balance = curr
    elif ending_balance is not None:
        # Work backwards from ending balance
        curr = to_decimal(ending_balance)
        for tx in reversed(chronological_txs):
            tx.balance = curr
            if tx.incoming is not None:
                curr -= tx.incoming
            if tx.outgoing is not None:
                curr += abs(tx.outgoing)
    else:
        # Default starting at 0.00
        curr = Decimal("0.00")
        for tx in chronological_txs:
            if tx.incoming is not None:
                curr += tx.incoming
            if tx.outgoing is not None:
                curr -= abs(tx.outgoing)
            tx.balance = curr

    latest_balance = chronological_txs[-1].balance if chronological_txs else Decimal("0.00")
    return latest_balance
