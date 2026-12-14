"""
Pixel-perfect PyMuPDF Renderer for Lloyds Bank Statements.
Renders vectors, logos, and typography with sub-pixel alignment.
"""

import os
from typing import List, Optional
import pymupdf

from .constants import (
    PAGE_WIDTH, PAGE_HEIGHT, LEFT_MARGIN, RIGHT_MARGIN, CONTENT_WIDTH,
    COLOR_BLACK, COLOR_LINE, LINE_WIDTH,
    FONT_REGULAR, FONT_BOLD, LOGO_PATH, LOGO_RECT,
    HEADER_DATE_X, HEADER_DATE_Y, PAGE_NUM_Y, PAGE_NUM_RIGHT_X,
    ADDR_REQUESTED_Y, ADDR_START_Y, ADDR_LINE_HEIGHT, ADDR_X,
    ACCOUNT_TITLE_X, ACCOUNT_TITLE_Y,
    SORT_CODE_LABEL_X, SORT_CODE_LABEL_Y, SORT_CODE_VAL_X,
    ACC_NUM_LABEL_X, ACC_NUM_LABEL_Y, ACC_NUM_VAL_X,
    ACC_TYPE_Y_P1, ACC_TYPE_X, PERIOD_Y_P1, PERIOD_RIGHT_X,
    SUMMARY_TOP_LINE_Y, SUMMARY_ROW1_Y, SUMMARY_ROW2_Y,
    SUMMARY_LEFT_COL_LABEL_X, SUMMARY_LEFT_COL_VAL_RIGHT_X,
    SUMMARY_RIGHT_COL_LABEL_X, SUMMARY_RIGHT_COL_VAL_RIGHT_X,
    ACC_TYPE_Y_PN, SORT_CODE_LABEL_Y_PN, ACC_NUM_LABEL_Y_PN,
    TXN_TITLE_X, TXN_TITLE_Y_P1, TXN_TITLE_Y_PN,
    TABLE_HEADER_TOP_Y_P1, TABLE_HEADER_BOTTOM_Y_P1,
    TABLE_HEADER_TOP_Y_PN, TABLE_HEADER_BOTTOM_Y_PN,
    ROW_HEIGHT, TXN_BASELINE_OFFSET, COL_DIVIDERS,
    COL_HEADER_DATE_X, COL_HEADER_DESC_X, COL_HEADER_TYPE_X,
    COL_HEADER_MONEY_IN_X, COL_HEADER_MONEY_OUT_X, COL_HEADER_BALANCE_X,
    COL_DATE_X, COL_DESC_X, COL_TYPE_X,
    COL_MONEY_IN_RIGHT_X, COL_MONEY_OUT_RIGHT_X, COL_BALANCE_RIGHT_X,
    CONTINUED_X, CONTINUED_Y_P1, CONTINUED_Y_PN,
    LEGEND_TITLE_X, LEGEND_TITLE_Y, LEGEND_LINE_Y, LEGEND_ROW_START_Y, LEGEND_ROW_STEP,
    LEGEND_COL1_CODE_X, LEGEND_COL1_TEXT_X, LEGEND_COL2_CODE_X, LEGEND_COL2_TEXT_X,
    LEGEND_COL3_CODE_X, LEGEND_COL3_TEXT_X, LEGEND_COL4_CODE_X, LEGEND_COL4_TEXT_X,
    LEGEND_ROWS_DATA,
    FOOTER_LINE1_Y, FOOTER_PHONE_X, FOOTER_LEGAL1_Y, FOOTER_LEGAL2_Y, FOOTER_LEGAL3_Y,
    FOOTER_HELP_TEXT, FOOTER_PHONE_TEXT,
    FOOTER_LEGAL1_TEXT, FOOTER_LEGAL2_TEXT, FOOTER_LEGAL3_TEXT
)
from .models import Statement, Transaction, format_money
from .layout_engine import PageLayout

class LloydsRenderer:
    def __init__(self, logo_path: str = LOGO_PATH):
        self.logo_path = logo_path
        self.font_reg = pymupdf.Font(FONT_REGULAR)
        self.font_bold = pymupdf.Font(FONT_BOLD)

    def render(self, statement: Statement, pages: List[PageLayout]) -> pymupdf.Document:
        doc = pymupdf.open()
        for layout in pages:
            page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
            self._render_page(page, statement, layout)
        return doc

    def _draw_text(
        self,
        page: pymupdf.Page,
        x: float,
        y: float,
        text: str,
        font: str = FONT_REGULAR,
        size: float = 9.0,
        color: tuple = COLOR_BLACK,
        align: str = "left",
        right_x: Optional[float] = None
    ):
        if not text:
            return
        
        f_obj = self.font_bold if font == FONT_BOLD else self.font_reg
        
        if align == "right" and right_x is not None:
            w = f_obj.text_length(text, fontsize=size)
            x = right_x - w
        elif align == "center" and right_x is not None:
            w = f_obj.text_length(text, fontsize=size)
            x = x + (right_x - x - w) / 2.0

        page.insert_text(
            pymupdf.Point(x, y),
            text,
            fontname=font,
            fontsize=size,
            color=color
        )

    def _draw_line(self, page: pymupdf.Page, p1: tuple, p2: tuple, color: tuple = COLOR_LINE, width: float = LINE_WIDTH):
        page.draw_line(pymupdf.Point(p1[0], p1[1]), pymupdf.Point(p2[0], p2[1]), color=color, width=width)

    def _render_page(self, page: pymupdf.Page, stmt: Statement, layout: PageLayout):
        # 1. Logo
        if os.path.exists(self.logo_path):
            page.insert_image(LOGO_RECT, filename=self.logo_path)

        # 2. Header (Date and Page Number)
        self._draw_text(page, HEADER_DATE_X, HEADER_DATE_Y, stmt.statement_info.statement_date, font=FONT_BOLD, size=9.0)
        page_str = f"Page {layout.page_number} of {layout.total_pages}"
        self._draw_text(page, 0, PAGE_NUM_Y, page_str, font=FONT_BOLD, size=9.0, align="right", right_x=PAGE_NUM_RIGHT_X)

        # 3. Page 1 or Page 2+ Top Block
        if layout.page_number == 1:
            self._render_page1_header_and_summary(page, stmt)
            table_header_top_y = TABLE_HEADER_TOP_Y_P1
            table_header_bottom_y = TABLE_HEADER_BOTTOM_Y_P1
            txn_title_y = TXN_TITLE_Y_P1
        else:
            self._render_pagen_header(page, stmt)
            table_header_top_y = TABLE_HEADER_TOP_Y_PN
            table_header_bottom_y = TABLE_HEADER_BOTTOM_Y_PN
            txn_title_y = TXN_TITLE_Y_PN

        # 4. Transactions Title & Table Header
        self._draw_text(page, TXN_TITLE_X, txn_title_y, "Your Transactions", font=FONT_BOLD, size=12.0)
        self._render_table_header(page, table_header_top_y, table_header_bottom_y)

        # 5. Transactions Rows
        curr_y_top = table_header_bottom_y
        for tx in layout.transactions:
            self._render_transaction_row(page, curr_y_top, tx)
            curr_y_top += ROW_HEIGHT

        # 6. Continued notice
        if layout.has_continued:
            cont_y = CONTINUED_Y_P1 if layout.page_number == 1 else CONTINUED_Y_PN
            self._draw_text(page, CONTINUED_X, cont_y, "(Continued on next page)", font=FONT_REGULAR, size=9.0)

        # 7. Legend (if present on this page)
        if layout.has_legend:
            self._render_legend(page)

        # 8. Footer
        self._render_footer(page)

    def _render_page1_header_and_summary(self, page: pymupdf.Page, stmt: Statement):
        # Document requested by
        self._draw_text(page, ADDR_X, ADDR_REQUESTED_Y, "Document requested by:", font=FONT_REGULAR, size=8.0)
        
        # Name and Address lines
        y = ADDR_START_Y
        if stmt.customer.name:
            self._draw_text(page, ADDR_X, y, stmt.customer.name, font=FONT_REGULAR, size=9.0)
            y += ADDR_LINE_HEIGHT
        for line in stmt.customer.address_lines:
            self._draw_text(page, ADDR_X, y, line, font=FONT_REGULAR, size=9.0)
            y += ADDR_LINE_HEIGHT

        # Your Account
        self._draw_text(page, ACCOUNT_TITLE_X, ACCOUNT_TITLE_Y, "Your Account", font=FONT_REGULAR, size=12.0)
        
        # Sort Code
        self._draw_text(page, SORT_CODE_LABEL_X, SORT_CODE_LABEL_Y, "Sort Code", font=FONT_BOLD, size=9.0)
        self._draw_text(page, SORT_CODE_VAL_X, SORT_CODE_LABEL_Y, stmt.account.sort_code, font=FONT_REGULAR, size=9.0)

        # Account Number
        self._draw_text(page, ACC_NUM_LABEL_X, ACC_NUM_LABEL_Y, "Account Number", font=FONT_BOLD, size=9.0)
        self._draw_text(page, ACC_NUM_VAL_X, ACC_NUM_LABEL_Y, stmt.account.account_number, font=FONT_REGULAR, size=9.0)

        # Account Type & Statement Period
        self._draw_text(page, ACC_TYPE_X, ACC_TYPE_Y_P1, stmt.account.account_type, font=FONT_REGULAR, size=12.0)
        period_str = f"{stmt.statement_info.period_from} to {stmt.statement_info.period_to}"
        self._draw_text(page, 0, PERIOD_Y_P1, period_str, font=FONT_REGULAR, size=12.0, align="right", right_x=PERIOD_RIGHT_X)

        # Summary horizontal line: (57.0, 199.25) -> (538.0, 199.25)
        self._draw_line(page, (LEFT_MARGIN, SUMMARY_TOP_LINE_Y), (RIGHT_MARGIN, SUMMARY_TOP_LINE_Y))

        # Summary Row 1: Money In & Balance on start
        self._draw_text(page, SUMMARY_LEFT_COL_LABEL_X, SUMMARY_ROW1_Y, "Money In", font=FONT_BOLD, size=9.0)
        m_in_str = format_money(stmt.summary.money_in, include_pound=True)
        self._draw_text(page, 0, SUMMARY_ROW1_Y, m_in_str, font=FONT_REGULAR, size=9.0, align="right", right_x=SUMMARY_LEFT_COL_VAL_RIGHT_X)

        bal_start_lbl = f"Balance on {stmt.summary.balance_start_date}"
        self._draw_text(page, SUMMARY_RIGHT_COL_LABEL_X, SUMMARY_ROW1_Y, bal_start_lbl, font=FONT_BOLD, size=9.0)
        bal_start_str = format_money(stmt.summary.balance_start, include_pound=True)
        self._draw_text(page, 0, SUMMARY_ROW1_Y, bal_start_str, font=FONT_REGULAR, size=9.0, align="right", right_x=SUMMARY_RIGHT_COL_VAL_RIGHT_X)

        # Summary Row 2: Money Out & Balance on end
        self._draw_text(page, SUMMARY_LEFT_COL_LABEL_X, SUMMARY_ROW2_Y, "Money Out", font=FONT_BOLD, size=9.0)
        m_out_str = format_money(stmt.summary.money_out, include_pound=True)
        self._draw_text(page, 0, SUMMARY_ROW2_Y, m_out_str, font=FONT_REGULAR, size=9.0, align="right", right_x=SUMMARY_LEFT_COL_VAL_RIGHT_X)

        bal_end_lbl = f"Balance on {stmt.summary.balance_end_date}"
        self._draw_text(page, SUMMARY_RIGHT_COL_LABEL_X, SUMMARY_ROW2_Y, bal_end_lbl, font=FONT_BOLD, size=9.0)
        bal_end_str = format_money(stmt.summary.balance_end, include_pound=True)
        self._draw_text(page, 0, SUMMARY_ROW2_Y, bal_end_str, font=FONT_REGULAR, size=9.0, align="right", right_x=SUMMARY_RIGHT_COL_VAL_RIGHT_X)

    def _render_pagen_header(self, page: pymupdf.Page, stmt: Statement):
        self._draw_text(page, ACC_TYPE_X, ACC_TYPE_Y_PN, stmt.account.account_type, font=FONT_REGULAR, size=12.0)
        self._draw_text(page, SORT_CODE_LABEL_X, SORT_CODE_LABEL_Y_PN, "Sort Code", font=FONT_BOLD, size=9.0)
        self._draw_text(page, SORT_CODE_VAL_X, SORT_CODE_LABEL_Y_PN, stmt.account.sort_code, font=FONT_REGULAR, size=9.0)

        self._draw_text(page, ACC_NUM_LABEL_X, ACC_NUM_LABEL_Y_PN, "Account Number", font=FONT_BOLD, size=9.0)
        self._draw_text(page, ACC_NUM_VAL_X, ACC_NUM_LABEL_Y_PN, stmt.account.account_number, font=FONT_REGULAR, size=9.0)

    def _render_table_header(self, page: pymupdf.Page, top_y: float, bottom_y: float):
        # Full top and bottom horizontal borders across entire table width
        self._draw_line(page, (LEFT_MARGIN, top_y), (RIGHT_MARGIN, top_y))
        self._draw_line(page, (LEFT_MARGIN, bottom_y), (RIGHT_MARGIN, bottom_y))

        # Vertical divider lines through header row
        for div_x in COL_DIVIDERS:
            self._draw_line(page, (div_x, top_y), (div_x, bottom_y))

        # Header text
        baseline_y = top_y + TXN_BASELINE_OFFSET
        self._draw_text(page, COL_HEADER_DATE_X, baseline_y, "Date", font=FONT_BOLD, size=9.0)
        self._draw_text(page, COL_HEADER_DESC_X, baseline_y, "Description", font=FONT_BOLD, size=9.0)
        self._draw_text(page, COL_HEADER_TYPE_X, baseline_y, "Type", font=FONT_BOLD, size=9.0)
        self._draw_text(page, COL_HEADER_MONEY_IN_X, baseline_y, "Money In (£)", font=FONT_BOLD, size=9.0)
        self._draw_text(page, COL_HEADER_MONEY_OUT_X, baseline_y, "Money Out (£)", font=FONT_BOLD, size=9.0)
        self._draw_text(page, COL_HEADER_BALANCE_X, baseline_y, "Balance (£)", font=FONT_BOLD, size=9.0)

    def _render_transaction_row(self, page: pymupdf.Page, top_y: float, tx: Transaction):
        bottom_y = top_y + ROW_HEIGHT
        baseline_y = top_y + TXN_BASELINE_OFFSET

        # Vertical divider lines for the transaction row
        for div_x in COL_DIVIDERS:
            self._draw_line(page, (div_x, top_y), (div_x, bottom_y))

        # Date
        if tx.date:
            self._draw_text(page, COL_DATE_X, baseline_y, tx.date, font=FONT_REGULAR, size=9.0)

        # Description
        if tx.description:
            self._draw_text(page, COL_DESC_X, baseline_y, tx.description, font=FONT_REGULAR, size=9.0)

        # Type
        if tx.type:
            self._draw_text(page, COL_TYPE_X, baseline_y, tx.type, font=FONT_REGULAR, size=9.0)

        # Money In (Right aligned)
        if tx.money_in is not None:
            val_str = format_money(tx.money_in, include_pound=False)
            self._draw_text(page, 0, baseline_y, val_str, font=FONT_REGULAR, size=9.0, align="right", right_x=COL_MONEY_IN_RIGHT_X)

        # Money Out (Right aligned)
        if tx.money_out is not None:
            val_str = format_money(tx.money_out, include_pound=False)
            self._draw_text(page, 0, baseline_y, val_str, font=FONT_REGULAR, size=9.0, align="right", right_x=COL_MONEY_OUT_RIGHT_X)

        # Balance (Right aligned)
        if tx.balance is not None:
            val_str = format_money(tx.balance, include_pound=False)
            self._draw_text(page, 0, baseline_y, val_str, font=FONT_REGULAR, size=9.0, align="right", right_x=COL_BALANCE_RIGHT_X)

    def _render_legend(self, page: pymupdf.Page):
        # Heading
        self._draw_text(page, LEGEND_TITLE_X, LEGEND_TITLE_Y, "Transaction types", font=FONT_BOLD, size=12.0)
        # Line
        self._draw_line(page, (LEFT_MARGIN, LEGEND_LINE_Y), (RIGHT_MARGIN, LEGEND_LINE_Y))

        # 5 rows
        curr_y = LEGEND_ROW_START_Y
        for row in LEGEND_ROWS_DATA:
            # col 1
            if row[0][0]:
                self._draw_text(page, LEGEND_COL1_CODE_X, curr_y, row[0][0], font=FONT_BOLD, size=9.0)
                self._draw_text(page, LEGEND_COL1_TEXT_X, curr_y, row[0][1], font=FONT_REGULAR, size=9.0)
            # col 2
            if row[1][0]:
                self._draw_text(page, LEGEND_COL2_CODE_X, curr_y, row[1][0], font=FONT_BOLD, size=9.0)
                self._draw_text(page, LEGEND_COL2_TEXT_X, curr_y, row[1][1], font=FONT_REGULAR, size=9.0)
            # col 3
            if row[2][0]:
                self._draw_text(page, LEGEND_COL3_CODE_X, curr_y, row[2][0], font=FONT_BOLD, size=9.0)
                self._draw_text(page, LEGEND_COL3_TEXT_X, curr_y, row[2][1], font=FONT_REGULAR, size=9.0)
            # col 4
            if row[3][0]:
                self._draw_text(page, LEGEND_COL4_CODE_X, curr_y, row[3][0], font=FONT_BOLD, size=9.0)
                self._draw_text(page, LEGEND_COL4_TEXT_X, curr_y, row[3][1], font=FONT_REGULAR, size=9.0)

            curr_y += LEGEND_ROW_STEP

    def _render_footer(self, page: pymupdf.Page):
        # Help text
        self._draw_text(page, LEFT_MARGIN, FOOTER_LINE1_Y, FOOTER_HELP_TEXT, font=FONT_REGULAR, size=6.2)
        self._draw_text(page, FOOTER_PHONE_X, FOOTER_LINE1_Y, FOOTER_PHONE_TEXT, font=FONT_BOLD, size=6.2)

        # Legal lines
        self._draw_text(page, LEFT_MARGIN, FOOTER_LEGAL1_Y, FOOTER_LEGAL1_TEXT, font=FONT_REGULAR, size=6.2)
        self._draw_text(page, LEFT_MARGIN, FOOTER_LEGAL2_Y, FOOTER_LEGAL2_TEXT, font=FONT_REGULAR, size=6.2)
        self._draw_text(page, LEFT_MARGIN, FOOTER_LEGAL3_Y, FOOTER_LEGAL3_TEXT, font=FONT_REGULAR, size=6.2)
