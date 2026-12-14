"""Pagination and row layout engine for Wise statements."""

from dataclasses import dataclass, field
from typing import List, Tuple
import pymupdf
from .constants import (
    FONT_SIZE_TX_DESC,
    DESC_MAX_WIDTH,
    ROW_HEIGHT_1LINE,
    ROW_HEIGHT_2LINE,
    ROW_DESC_LINE2_OFFSET,
    ROW_SUB_OFFSET_1LINE,
    ROW_SUB_OFFSET_2LINE,
    ROW_AMT_OFFSET,
    ROW_LINE_OFFSET_FROM_SUB,
    P1_ROW1_DESC_Y,
    PN_ROW1_DESC_Y,
    PAGE_MAX_CONTENT_Y,
    MAX_TX_PAGE_1,
    MAX_TX_PAGE_N,
)
from .models import Transaction


@dataclass
class RowLayout:
    tx: Transaction
    desc_lines: List[str]
    y_desc: float
    y_sub: float
    y_amt: float
    y_line: float
    height: float


@dataclass
class PageLayout:
    page_number: int
    rows: List[RowLayout] = field(default_factory=list)
    has_header: bool = False
    has_disclaimer: bool = False
    disclaimer_y0: float = 0.0


def wrap_text(text: str, font: pymupdf.Font, fontsize: float, max_width: float) -> List[str]:
    """Wraps text into at most 2 lines based on text width."""
    if font.text_length(text, fontsize) <= max_width:
        return [text]

    words = text.split()
    line1 = []
    line2 = []

    for word in words:
        test_line = " ".join(line1 + [word])
        if font.text_length(test_line, fontsize) <= max_width and not line2:
            line1.append(word)
        else:
            line2.append(word)

    res = [" ".join(line1)]
    if line2:
        res.append(" ".join(line2))
    return res


def layout_statement(
    transactions: List[Transaction],
    font: pymupdf.Font
) -> List[PageLayout]:
    """
    Splits transactions across pages following exact Wise pagination geometry.
    Page 1: Up to 11 transactions (fits y <= 805 pt)
    Pages 2+: Up to 20 transactions (fits y <= 805 pt)
    Final page: Places regulatory disclaimer if space allows.
    """
    pages: List[PageLayout] = []
    tx_idx = 0
    total_tx = len(transactions)

    # 1. Page 1
    page1 = PageLayout(page_number=1, has_header=True)
    cur_y_desc = P1_ROW1_DESC_Y
    p1_count = 0

    while tx_idx < total_tx and p1_count < MAX_TX_PAGE_1:
        tx = transactions[tx_idx]
        desc_lines = tx.desc_lines or wrap_text(tx.description, font, FONT_SIZE_TX_DESC, DESC_MAX_WIDTH)
        is_multiline = len(desc_lines) > 1
        height = ROW_HEIGHT_2LINE if is_multiline else ROW_HEIGHT_1LINE

        y_sub = cur_y_desc + (ROW_SUB_OFFSET_2LINE if is_multiline else ROW_SUB_OFFSET_1LINE)
        y_amt = cur_y_desc + ROW_AMT_OFFSET
        y_line = y_sub + ROW_LINE_OFFSET_FROM_SUB

        if y_line > PAGE_MAX_CONTENT_Y:
            break

        row = RowLayout(
            tx=tx,
            desc_lines=desc_lines,
            y_desc=cur_y_desc,
            y_sub=y_sub,
            y_amt=y_amt,
            y_line=y_line,
            height=height
        )
        page1.rows.append(row)
        cur_y_desc += height
        tx_idx += 1
        p1_count += 1

    pages.append(page1)

    # 2. Continuation pages
    page_num = 2
    while tx_idx < total_tx:
        cur_page = PageLayout(page_number=page_num, has_header=False)
        cur_y_desc = PN_ROW1_DESC_Y
        page_tx_count = 0

        while tx_idx < total_tx and page_tx_count < MAX_TX_PAGE_N:
            tx = transactions[tx_idx]
            desc_lines = tx.desc_lines or wrap_text(tx.description, font, FONT_SIZE_TX_DESC, DESC_MAX_WIDTH)
            is_multiline = len(desc_lines) > 1
            height = ROW_HEIGHT_2LINE if is_multiline else ROW_HEIGHT_1LINE

            y_sub = cur_y_desc + (ROW_SUB_OFFSET_2LINE if is_multiline else ROW_SUB_OFFSET_1LINE)
            y_amt = cur_y_desc + ROW_AMT_OFFSET
            y_line = y_sub + ROW_LINE_OFFSET_FROM_SUB

            if y_line > PAGE_MAX_CONTENT_Y:
                break

            row = RowLayout(
                tx=tx,
                desc_lines=desc_lines,
                y_desc=cur_y_desc,
                y_sub=y_sub,
                y_amt=y_amt,
                y_line=y_line,
                height=height
            )
            cur_page.rows.append(row)
            cur_y_desc += height
            tx_idx += 1
            page_tx_count += 1

        pages.append(cur_page)
        page_num += 1

    # 3. Final disclaimer placement
    last_page = pages[-1]
    last_row_line = last_page.rows[-1].y_line if last_page.rows else (P1_ROW1_DESC_Y if last_page.has_header else PN_ROW1_DESC_Y)

    # Disclaimer takes ~60 pt (starts at y_disclaimer = last_row_line + 31.725 pt)
    disclaimer_start_y = last_row_line + 31.725
    if disclaimer_start_y + 60.0 <= PAGE_MAX_CONTENT_Y:
        last_page.has_disclaimer = True
        last_page.disclaimer_y0 = disclaimer_start_y
    else:
        # Create an extra final page for disclaimer
        extra_page = PageLayout(
            page_number=len(pages) + 1,
            has_header=False,
            has_disclaimer=True,
            disclaimer_y0=PN_ROW1_DESC_Y
        )
        pages.append(extra_page)

    return pages
