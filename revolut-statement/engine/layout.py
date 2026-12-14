"""
engine/layout.py - Layout planning and auto-pagination engine for Revolut statements.
"""

from typing import List, Dict, Any, Tuple
from constants import (
    ROW_HEIGHT_0_SUBLINE,
    ROW_HEIGHT_1_SUBLINE,
    ROW_SUBLINE_STEP_DY,
    MAX_TABLE_Y_P1,
    MAX_TABLE_Y_PAGE_N,
    P1_TRANSACTIONS_FIRST_ROW_TOP_Y,
    P2_TRANSACTIONS_FIRST_ROW_TOP_Y,
    REVERTED_HEADER_DY,
    REVERTED_LINE_DY
)
from engine.models import StatementData, Transaction, PendingItem, RevertedItem

def calculate_row_height(num_sublines: int) -> float:
    """
    Computes exact row height in points based on subline count.
    0 sublines -> 19.13 pt
    1 subline  -> 24.00 pt
    2 sublines -> 29.25 pt
    3 sublines -> 34.50 pt
    4 sublines -> 39.75 pt
    """
    if num_sublines <= 0:
        return ROW_HEIGHT_0_SUBLINE
    return ROW_HEIGHT_1_SUBLINE + (num_sublines - 1) * ROW_SUBLINE_STEP_DY

class PagePlan:
    def __init__(self, page_number: int, is_first_page: bool = False):
        self.page_number = page_number
        self.is_first_page = is_first_page
        
        # Sections to render on this page
        self.render_customer_details: bool = is_first_page
        self.render_summary_table: bool = is_first_page
        self.render_pending_section: bool = False
        self.pending_items: List[PendingItem] = []
        
        self.render_transactions_header: bool = False
        self.transactions: List[Tuple[Transaction, float, float]] = []  # (tx, y_top, row_height)
        
        self.render_reverted_header: bool = False
        self.reverted_title_y: float = 0.0
        self.reverted_items: List[Tuple[RevertedItem, float, float]] = []  # (rev_item, y_top, row_height)

def plan_statement_pages(stmt: StatementData) -> List[PagePlan]:
    """
    Distributes pending items, account transactions, and reverted items
    across pages according to exact coordinate boundaries.
    """
    pages: List[PagePlan] = []
    
    # --- PAGE 1 ---
    p1 = PagePlan(page_number=1, is_first_page=True)
    pages.append(p1)
    
    # Check pending items
    if stmt.pending_items:
        p1.render_pending_section = True
        p1.pending_items = stmt.pending_items
    
    # Transactions on Page 1
    p1.render_transactions_header = True
    current_y = P1_TRANSACTIONS_FIRST_ROW_TOP_Y
    tx_idx = 0
    total_tx = len(stmt.transactions)
    
    while tx_idx < total_tx:
        tx = stmt.transactions[tx_idx]
        h = calculate_row_height(len(tx.sublines))
        if current_y + h <= MAX_TABLE_Y_P1:
            p1.transactions.append((tx, current_y, h))
            current_y += h
            tx_idx += 1
        else:
            break
            
    # --- SUBSEQUENT PAGES FOR TRANSACTIONS ---
    while tx_idx < total_tx:
        page_num = len(pages) + 1
        page = PagePlan(page_number=page_num, is_first_page=False)
        page.render_transactions_header = True
        current_y = P2_TRANSACTIONS_FIRST_ROW_TOP_Y
        
        while tx_idx < total_tx:
            tx = stmt.transactions[tx_idx]
            h = calculate_row_height(len(tx.sublines))
            if current_y + h <= MAX_TABLE_Y_PAGE_N:
                page.transactions.append((tx, current_y, h))
                current_y += h
                tx_idx += 1
            else:
                break
        pages.append(page)
        
    # --- REVERTED TRANSACTIONS ---
    if stmt.reverted_items:
        last_page = pages[-1]
        
        # Calculate height needed for reverted section
        reverted_header_height = 45.0  # title + header table
        reverted_items_height = sum(calculate_row_height(len(item.sublines)) for item in stmt.reverted_items)
        total_reverted_height = reverted_header_height + reverted_items_height
        
        # Can it fit on last page?
        if not last_page.is_first_page and (current_y + total_reverted_height + 30.0 <= MAX_TABLE_Y_PAGE_N):
            # Render on same page below transactions
            last_page.render_reverted_header = True
            last_page.reverted_title_y = current_y + 30.0
            rev_y = last_page.reverted_title_y + REVERTED_LINE_DY
            for item in stmt.reverted_items:
                h = calculate_row_height(len(item.sublines))
                last_page.reverted_items.append((item, rev_y, h))
                rev_y += h
        else:
            # Create a new dedicated page for reverted items
            rev_page = PagePlan(page_number=len(pages) + 1, is_first_page=False)
            rev_page.render_reverted_header = True
            rev_page.reverted_title_y = 159.04
            rev_y = 159.04 + REVERTED_LINE_DY
            for item in stmt.reverted_items:
                h = calculate_row_height(len(item.sublines))
                rev_page.reverted_items.append((item, rev_y, h))
                rev_y += h
            pages.append(rev_page)
            
    return pages
