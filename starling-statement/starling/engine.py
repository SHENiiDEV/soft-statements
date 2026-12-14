from decimal import Decimal, ROUND_HALF_UP
from typing import List, Tuple
from starling.models import StatementData, Transaction
from starling.constants import (
    PAGE1_TRANSACTION_START_Y, PAGE1_MAX_ROW_Y,
    CONT_PAGE_FIRST_ROW_Y, CONT_PAGE_MAX_ROW_Y,
    ROW_HEIGHT_STEP, INTEREST_MIN_SPACE
)

def format_currency(amount: Decimal) -> str:
    """Format decimal amount as £XXX.XX with 2 decimal places."""
    return f"£{amount:.2f}"

def process_financials(statement: StatementData) -> StatementData:
    """
    Process transactions using strict Decimal arithmetic:
    1. Compute running balance.
    2. Sum totals in and out.
    3. Determine last transaction of each distinct date (End of Day).
    """
    curr_balance = statement.opening_balance
    total_in = Decimal("0.00")
    total_out = Decimal("0.00")

    # Pass 1: Compute balances and running totals
    for idx, t in enumerate(statement.transactions):
        if t.amount_in is not None and t.amount_in > Decimal("0.00"):
            curr_balance += t.amount_in
            total_in += t.amount_in
        if t.amount_out is not None and t.amount_out > Decimal("0.00"):
            curr_balance -= t.amount_out
            total_out += t.amount_out
        
        t.balance = curr_balance

    # Pass 2: Mark last transaction of each date
    num_tx = len(statement.transactions)
    for i in range(num_tx):
        curr_date = statement.transactions[i].date
        is_last = (i == num_tx - 1) or (statement.transactions[i + 1].date != curr_date)
        statement.transactions[i].is_last_of_day = is_last

    statement.total_in = total_in
    statement.total_out = total_out
    statement.closing_balance = curr_balance

    return statement


def paginate_statement(statement: StatementData) -> List[List[Transaction]]:
    """
    Paginate transactions according to Starling Bank statement rules:
    - Page 1: Opening balance is printed at y=342. Transactions start at y=354 up to y=750 (max 34 tx).
    - Page 2+: Transactions start at y=102 up to y=750 (max 55 tx per page).
    - Returns a list of pages, where each page contains a list of transactions.
    """
    max_p1 = int((PAGE1_MAX_ROW_Y - PAGE1_TRANSACTION_START_Y) // ROW_HEIGHT_STEP) + 1  # 34 transactions
    max_cont = int((CONT_PAGE_MAX_ROW_Y - CONT_PAGE_FIRST_ROW_Y) // ROW_HEIGHT_STEP) + 1  # 55 transactions

    pages = []
    tx_list = statement.transactions

    if not tx_list:
        return [[]]

    # Page 1
    p1_tx = tx_list[:max_p1]
    pages.append(p1_tx)
    remaining = tx_list[max_p1:]

    # Continuation pages
    while remaining:
        p_tx = remaining[:max_cont]
        pages.append(p_tx)
        remaining = remaining[max_cont:]

    # Check if last page has room for Interest Section
    last_page_tx = pages[-1]
    if len(pages) == 1:
        last_y = PAGE1_TRANSACTION_START_Y + (len(last_page_tx) - 1) * ROW_HEIGHT_STEP
    else:
        last_y = CONT_PAGE_FIRST_ROW_Y + (len(last_page_tx) - 1) * ROW_HEIGHT_STEP

    # If last page cannot fit interest section, append an empty page for terms/interest
    if last_y + 8.0 + INTEREST_MIN_SPACE > CONT_PAGE_MAX_ROW_Y:
        pages.append([])

    return pages
