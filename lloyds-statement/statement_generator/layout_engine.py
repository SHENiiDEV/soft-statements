"""
Pagination and layout engine for Lloyds bank statements.
Determines page breaks, transaction placement per page, and legend placement.
"""

from typing import List, Dict, Any, Tuple
from .constants import (
    PAGE1_TXN_CAPACITY,
    PAGEN_TXN_CAPACITY,
    LAST_PAGE_LEGEND_MAX_TXN
)
from .models import Statement, Transaction

class PageLayout:
    def __init__(self, page_number: int, total_pages: int, transactions: List[Transaction], has_legend: bool, has_continued: bool):
        self.page_number = page_number
        self.total_pages = total_pages
        self.transactions = transactions
        self.has_legend = has_legend
        self.has_continued = has_continued

class LayoutEngine:
    def __init__(
        self,
        p1_capacity: int = PAGE1_TXN_CAPACITY,
        pn_capacity: int = PAGEN_TXN_CAPACITY,
        last_page_max_with_legend: int = LAST_PAGE_LEGEND_MAX_TXN
    ):
        self.p1_capacity = p1_capacity
        self.pn_capacity = pn_capacity
        self.last_page_max_with_legend = last_page_max_with_legend

    def paginate(self, statement: Statement) -> List[PageLayout]:
        all_tx = statement.transactions
        total_tx = len(all_tx)

        # Case 1: Fits entirely on a single page with legend (<= 12 transactions)
        if total_tx <= 12:
            return [PageLayout(
                page_number=1,
                total_pages=1,
                transactions=all_tx,
                has_legend=True,
                has_continued=False
            )]

        # Case 2: Fits on Page 1 transactions area (<= 16), but legend goes to Page 2
        if total_tx <= self.p1_capacity:
            p1_tx = all_tx
            p2_tx = []
            return [
                PageLayout(page_number=1, total_pages=2, transactions=p1_tx, has_legend=False, has_continued=True),
                PageLayout(page_number=2, total_pages=2, transactions=p2_tx, has_legend=True, has_continued=False)
            ]

        # Case 3: Multi-page distribution
        pages_tx: List[List[Transaction]] = []
        
        # First page
        pages_tx.append(all_tx[:self.p1_capacity])
        remaining = all_tx[self.p1_capacity:]

        while remaining:
            if len(remaining) <= self.last_page_max_with_legend:
                # Fits on the final page with legend
                pages_tx.append(remaining)
                break
            elif len(remaining) <= self.pn_capacity:
                # Can fit transactions on full page, but legend needs another page
                pages_tx.append(remaining[:self.pn_capacity])
                pages_tx.append([])
                break
            else:
                pages_tx.append(remaining[:self.pn_capacity])
                remaining = remaining[self.pn_capacity:]

        total_pages = len(pages_tx)
        layouts = []
        for idx, tx_slice in enumerate(pages_tx):
            pno = idx + 1
            is_last = (pno == total_pages)
            has_continued = not is_last
            has_legend = is_last
            layouts.append(PageLayout(
                page_number=pno,
                total_pages=total_pages,
                transactions=tx_slice,
                has_legend=has_legend,
                has_continued=has_continued
            ))

        return layouts
