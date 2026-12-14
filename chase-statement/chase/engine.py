"""
Financial Engine and Pagination Engine for Chase Bank Statements.
Uses strict Decimal arithmetic to avoid any floating-point inaccuracies.
"""

from decimal import Decimal, ROUND_HALF_UP
from typing import List, Dict, Any, Tuple
from chase.models import StatementData, Transaction, StatementSummary
from chase.constants import (
    PAGE_1_MAX_TRANSACTIONS,
    CONT_PAGE_MAX_TRANSACTIONS,
    P1_FIRST_TRANSACTION_Y,
    CONT_FIRST_TRANSACTION_Y,
    ROW_HEIGHT_STEP,
    LEGAL_HEADER_Y
)


def format_currency(amount: Decimal, symbol: str = "£", include_sign: bool = False, is_balance: bool = False) -> str:
    """
    Format a Decimal amount with exact Chase style:
    - Comma separator for thousands: 1,234.56
    - Two decimal places
    - Currency symbol immediately before the number (or between sign and number: -£14.60, +£20.00)
    - Balance format: £164.56 (no sign)
    """
    if is_balance:
        # Preserve overdrafts in the displayed balance.
        abs_amt = abs(amount)
        formatted = f"{abs_amt:,.2f}"
        return f"{'-' if amount < 0 else ''}{symbol}{formatted}"

    if amount > 0:
        formatted = f"{amount:,.2f}"
        return f"+{symbol}{formatted}" if include_sign else f"{symbol}{formatted}"
    elif amount < 0:
        formatted = f"{abs(amount):,.2f}"
        return f"-{symbol}{formatted}"
    else:
        return f"{symbol}0.00"


def process_financials(data: StatementData) -> StatementData:
    """
    Calculate running balance for each transaction and overall statement summary
    using strict Decimal calculations.
    """
    curr_balance = Decimal(str(data.opening_balance))
    total_in = Decimal("0.00")
    total_out = Decimal("0.00")

    for tx in data.transactions:
        amt = Decimal(str(tx.amount))
        if amt > 0:
            total_in += amt
        else:
            total_out += abs(amt)
        
        curr_balance += amt
        tx.balance = curr_balance

    closing_balance = curr_balance

    data.summary = StatementSummary(
        opening_balance=Decimal(str(data.opening_balance)),
        money_in=total_in,
        money_out=total_out,
        closing_balance=closing_balance
    )

    return data


class PageLayout:
    def __init__(self, page_number: int, is_first_page: bool, is_terms_page: bool = False):
        self.page_number = page_number
        self.is_first_page = is_first_page
        self.is_terms_page = is_terms_page
        self.transactions: List[Transaction] = []
        self.has_opening_balance: bool = False
        self.has_closing_balance: bool = False
        self.has_legal_section: bool = False


def paginate_statement(data: StatementData) -> List[PageLayout]:
    """
    Paginate transactions according to exact Chase rules:
    - Page 1:
      - Opening balance row
      - Up to 7 transactions
    - Continuation pages:
      - Up to 15 transactions
    - Last transaction page:
      - Has Closing balance row immediately following the last transaction
      - If Closing balance baseline <= 446.55 pt (approx <= 7 transactions),
        the legal section ("Some useful information") fits on the same page.
      - If Closing balance baseline > 446.55 pt, legal section is pushed to an extra standalone terms page.
    """
    pages: List[PageLayout] = []
    all_txs = list(data.transactions)
    tx_idx = 0
    total_txs = len(all_txs)

    # Page 1
    p1 = PageLayout(page_number=1, is_first_page=True)
    p1.has_opening_balance = True

    p1_txs_count = min(PAGE_1_MAX_TRANSACTIONS, total_txs)
    p1.transactions = all_txs[0:p1_txs_count]
    tx_idx += p1_txs_count

    if tx_idx >= total_txs:
        # Statement fits completely on Page 1!
        p1.has_closing_balance = True
        # Check if legal section fits on Page 1:
        # Closing balance baseline = P1_FIRST_TRANSACTION_Y + p1_txs_count * ROW_HEIGHT_STEP
        closing_y = P1_FIRST_TRANSACTION_Y + (p1_txs_count * ROW_HEIGHT_STEP)
        if closing_y <= 650.0:  # Page 1 has more content above table
            p1.has_legal_section = True
            pages.append(p1)
            return pages
        else:
            pages.append(p1)
            p_terms = PageLayout(page_number=2, is_first_page=False, is_terms_page=True)
            p_terms.has_legal_section = True
            pages.append(p_terms)
            return pages

    pages.append(p1)

    # Continuation pages
    page_num = 2
    while tx_idx < total_txs:
        rem = total_txs - tx_idx
        p_cont = PageLayout(page_number=page_num, is_first_page=False)

        if rem <= CONT_PAGE_MAX_TRANSACTIONS:
            # All remaining transactions fit on this page
            p_cont.transactions = all_txs[tx_idx:total_txs]
            tx_idx = total_txs
            p_cont.has_closing_balance = True

            # Calculate closing balance row baseline:
            # First transaction at 236.55, subsequent at +30.00 each
            # Closing balance row is at 236.55 + (num_txs * 30.00)
            closing_y = CONT_FIRST_TRANSACTION_Y + (len(p_cont.transactions) * ROW_HEIGHT_STEP)

            # If closing_y <= 446.55 pt (7 transactions), legal section fits on this page!
            if closing_y <= 446.55:
                p_cont.has_legal_section = True
                pages.append(p_cont)
            else:
                pages.append(p_cont)
                # Extra page for legal section
                p_terms = PageLayout(page_number=page_num + 1, is_first_page=False, is_terms_page=True)
                p_terms.has_legal_section = True
                pages.append(p_terms)
            break
        else:
            # Full continuation page of 15 transactions
            p_cont.transactions = all_txs[tx_idx:tx_idx + CONT_PAGE_MAX_TRANSACTIONS]
            tx_idx += CONT_PAGE_MAX_TRANSACTIONS
            pages.append(p_cont)
            page_num += 1

    return pages
