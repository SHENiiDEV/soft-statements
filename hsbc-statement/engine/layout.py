"""
Layout & Pagination Engine for HSBC UK Statement.
Handles multi-line transactions, line budgeting, page breaks,
and relative placement of the FSCS block.
"""

from typing import List, Dict, Any, Tuple
from decimal import Decimal
import constants
from engine.financial import Transaction

class PageLayout:
    def __init__(self, page_number: int, sheet_number: int, is_page_one: bool):
        self.page_number = page_number
        self.sheet_number = sheet_number
        self.is_page_one = is_page_one
        self.transactions: List[Tuple[Transaction, float]] = [] # (transaction, start_y)
        self.brought_forward_balance: Decimal = Decimal("0.00")
        self.brought_forward_is_od: bool = False
        self.carried_forward_balance: Decimal = Decimal("0.00")
        self.carried_forward_is_od: bool = False
        self.carried_forward_y: float = 0.0
        self.has_fscs: bool = False
        self.fscs_y: float = 0.0

class LayoutEngine:
    @staticmethod
    def paginate(
        transactions: List[Transaction],
        opening_balance: Decimal,
        start_sheet_number: int = 1
    ) -> List[PageLayout]:
        pages: List[PageLayout] = []
        current_page_idx = 1
        current_sheet = start_sheet_number
        
        tx_idx = 0
        running_balance = opening_balance

        while tx_idx < len(transactions):
            is_p1 = (current_page_idx == 1)
            page = PageLayout(current_page_idx, current_sheet, is_p1)
            page.brought_forward_balance = abs(running_balance)
            page.brought_forward_is_od = (running_balance < Decimal("0.00"))
            
            # Determine line budget
            start_y = constants.P1_TX_START_Y if is_p1 else constants.P2_TX_START_Y
            max_lines = constants.P1_TX_MAX_LINES if is_p1 else constants.P2_TX_MAX_LINES
            max_bottom_y = 785.0 if is_p1 else 746.0

            current_y = start_y
            lines_used = 0

            # Fit as many transactions as possible
            while tx_idx < len(transactions):
                tx = transactions[tx_idx]
                tx_lines = max(1, len(tx.description))
                
                # Check if this transaction fits
                if lines_used + tx_lines > max_lines or (current_y + (tx_lines - 1) * constants.P1_TX_LINE_STEP > max_bottom_y):
                    # Does not fit on this page
                    break
                
                # Update running balance
                if tx.paid_in is not None:
                    running_balance += tx.paid_in
                if tx.paid_out is not None:
                    running_balance -= tx.paid_out

                page.transactions.append((tx, current_y))
                current_y += tx_lines * constants.P1_TX_LINE_STEP
                lines_used += tx_lines
                tx_idx += 1

            page.carried_forward_balance = abs(running_balance)
            page.carried_forward_is_od = (running_balance < Decimal("0.00"))

            # Carried forward line positioning
            if tx_idx >= len(transactions):
                # Final transaction page
                # If there are transactions, place below last transaction
                if page.transactions:
                    last_tx, last_y = page.transactions[-1]
                    last_tx_lines = max(1, len(last_tx.description))
                    page.carried_forward_y = last_y + (last_tx_lines - 1) * constants.P1_TX_LINE_STEP + 12.90
                else:
                    page.carried_forward_y = start_y + 12.90

                # Check if FSCS fits on this page
                fscs_top = page.carried_forward_y + constants.FSCS_SPACING_AFTER_BALANCE
                if fscs_top + constants.FSCS_BLOCK_TOTAL_HEIGHT <= (790.0 if is_p1 else 750.0):
                    page.has_fscs = True
                    page.fscs_y = fscs_top
                else:
                    # Will require separate FSCS page
                    page.has_fscs = False
            else:
                # Continuation page follows: carried forward at standard bottom position
                page.carried_forward_y = constants.P1_CARRIED_FORWARD_BOTTOM_Y if is_p1 else constants.P2_CARRIED_FORWARD_BOTTOM_Y

            pages.append(page)
            current_page_idx += 1
            current_sheet += 1

        # If FSCS didn't fit on the last transaction page, append an extra statement page for FSCS
        if not pages[-1].has_fscs:
            extra_page = PageLayout(current_page_idx, current_sheet, False)
            extra_page.brought_forward_balance = abs(running_balance)
            extra_page.brought_forward_is_od = (running_balance < Decimal("0.00"))
            extra_page.carried_forward_balance = abs(running_balance)
            extra_page.carried_forward_is_od = (running_balance < Decimal("0.00"))
            extra_page.carried_forward_y = constants.P2_BROUGHT_FORWARD_Y + 12.90
            extra_page.has_fscs = True
            extra_page.fscs_y = extra_page.carried_forward_y + constants.FSCS_SPACING_AFTER_BALANCE
            pages.append(extra_page)

        return pages
