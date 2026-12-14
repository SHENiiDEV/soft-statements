"""
PyMuPDF vector and typography renderer for NatWest Statement Generator.
Draws pixel-accurate bank statements with brand fonts, precise alignments,
and vector geometry matching original NatWest statements.
"""

import os
from typing import List, Dict, Any, Optional
import pymupdf

from .constants import (
    PAGE_WIDTH, PAGE_HEIGHT, LEFT_MARGIN, RIGHT_MARGIN,
    COLOR_BLACK, COLOR_GREY_LINE, COLOR_ZEBRA_BG, COLOR_BANNER_BG,
    LINE_WIDTH_THIN, FONT_BOLD, FONT_REGULAR, FONT_ARIAL,
    FONT_FILE_BOLD, FONT_FILE_REGULAR, FONT_FILE_ARIAL, LOGO_FILE,
    LOGO_RECT, HEADER_LABELS_Y, HEADER_VALUES_Y,
    HEADER_COL_NAME, HEADER_COL_ACC, HEADER_COL_SORT, HEADER_COL_PAGE,
    ADDRESS_X, ADDRESS_START_Y, ADDRESS_LINE_HEIGHT,
    SUMMARY_BOX_LEFT, SUMMARY_BOX_RIGHT, SUMMARY_DIVIDER_X,
    SUMMARY_TITLE_Y, SUMMARY_HEADER_Y, SUMMARY_TOP_Y, SUMMARY_HEADER_DIVIDER_Y,
    SUMMARY_BOTTOM_Y, SUMMARY_ROW_HEIGHT, SUMMARY_LABEL_X, SUMMARY_VALUE_RIGHT_X,
    SUMMARY_ROWS, BANNER_RECT,
    BANNER_FSCS_LINE1_X, BANNER_FSCS_LINE1_Y, BANNER_FSCS_LINE2_X, BANNER_FSCS_LINE2_Y,
    BANNER_WELCOME_X, BANNER_WELCOME_Y,
    NOTICE_LINE1_Y, NOTICE_LINK_X, NOTICE_LINE2_Y,
    COL_HEADER_DATE_X, COL_HEADER_DESC_X, COL_HEADER_PAID_IN_X,
    COL_HEADER_WITHDRAWN_X, COL_HEADER_BALANCE_X,
    COL_DATE_X, COL_DESC_X, COL_PAID_IN_RIGHT, COL_WITHDRAWN_RIGHT,
    COL_BALANCE_RIGHT, COL_OD_X, TXN_BASELINE_OFFSET,
    DEBIT_BOX_LEFT, DEBIT_BOX_RIGHT, DEBIT_HEADER_HEIGHT, DEBIT_CONTENT_HEIGHT,
    DEBIT_LABEL_X, DEBIT_UNARRANGED_X, DEBIT_VALUE_X,
    FOOTER_LEGAL_LINE1_Y, FOOTER_LEGAL_LINE2_Y, FOOTER_VERSION_Y, FOOTER_VERSION_X
)
from .models import Statement, StatementInfo, Transaction, format_money

class PDFRenderer:
    def __init__(
        self,
        font_bold_path: str = FONT_FILE_BOLD,
        font_regular_path: str = FONT_FILE_REGULAR,
        font_arial_path: str = FONT_FILE_ARIAL,
        logo_path: str = LOGO_FILE
    ):
        self.font_bold_path = font_bold_path
        self.font_regular_path = font_regular_path
        self.font_arial_path = font_arial_path
        self.logo_path = logo_path

        self.font_bold = pymupdf.Font(fontfile=font_bold_path)
        self.font_regular = pymupdf.Font(fontfile=font_regular_path)
        self.font_arial = pymupdf.Font(fontfile=font_arial_path)

    def _setup_page(self, page: pymupdf.Page) -> None:
        """Embeds standard fonts into the PDF page."""
        page.insert_font(fontname=FONT_BOLD, fontfile=self.font_bold_path)
        page.insert_font(fontname=FONT_REGULAR, fontfile=self.font_regular_path)
        page.insert_font(fontname=FONT_ARIAL, fontfile=self.font_arial_path)

    def draw_top_header(self, page: pymupdf.Page, info: StatementInfo, page_str: str) -> None:
        """Draws top header labels, values, and NatWest logo."""
        # Logo
        if os.path.exists(self.logo_path):
            r = pymupdf.Rect(*LOGO_RECT)
            page.insert_image(r, filename=self.logo_path)

        # Labels (Bold 8pt)
        page.insert_text(pymupdf.Point(HEADER_COL_NAME, HEADER_LABELS_Y), "Account Name", fontname=FONT_BOLD, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(HEADER_COL_ACC, HEADER_LABELS_Y), "Account No", fontname=FONT_BOLD, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(HEADER_COL_SORT, HEADER_LABELS_Y), "Sort Code", fontname=FONT_BOLD, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(HEADER_COL_PAGE, HEADER_LABELS_Y), "Page No", fontname=FONT_BOLD, fontsize=8.0, color=COLOR_BLACK)

        # Values (Regular 8pt)
        page.insert_text(pymupdf.Point(HEADER_COL_NAME, HEADER_VALUES_Y), info.account_name, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(HEADER_COL_ACC, HEADER_VALUES_Y), info.account_number, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(HEADER_COL_SORT, HEADER_VALUES_Y), info.sort_code, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(HEADER_COL_PAGE, HEADER_VALUES_Y), page_str, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)

    def draw_footer(self, page: pymupdf.Page, info: StatementInfo) -> None:
        """Draws legal disclaimer and RETSTMT version string at the bottom."""
        page.insert_text(pymupdf.Point(LEFT_MARGIN, FOOTER_LEGAL_LINE1_Y), info.legal_entity_line1, fontname=FONT_REGULAR, fontsize=6.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(LEFT_MARGIN, FOOTER_LEGAL_LINE2_Y), info.legal_entity_line2, fontname=FONT_REGULAR, fontsize=6.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(FOOTER_VERSION_X, FOOTER_VERSION_Y), info.version_code, fontname=FONT_REGULAR, fontsize=6.0, color=COLOR_BLACK)

    def draw_page1_summary(self, page: pymupdf.Page, info: StatementInfo) -> None:
        """Draws address block, Summary table, Banner, and Advice on Page 1."""
        # 1. Address block (Arial 9pt)
        curr_y = ADDRESS_START_Y
        for line in info.address_lines:
            line_clean = line.replace("\xa0", " ")
            page.insert_text(pymupdf.Point(ADDRESS_X, curr_y), line_clean, fontname=FONT_ARIAL, fontsize=9.0, color=COLOR_BLACK)
            curr_y += ADDRESS_LINE_HEIGHT

        # 2. Summary Table Title & Header
        page.insert_text(pymupdf.Point(SUMMARY_LABEL_X, SUMMARY_TITLE_Y), info.account_type, fontname=FONT_BOLD, fontsize=9.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(SUMMARY_LABEL_X, SUMMARY_HEADER_Y), "Summary", fontname=FONT_BOLD, fontsize=9.0, color=COLOR_BLACK)

        # Summary Grid Lines (black 0.75 pt)
        h_lines_y = [SUMMARY_TOP_Y, SUMMARY_HEADER_DIVIDER_Y]
        y_cursor = SUMMARY_HEADER_DIVIDER_Y
        for _ in range(len(SUMMARY_ROWS)):
            y_cursor += SUMMARY_ROW_HEIGHT
            h_lines_y.append(y_cursor)

        for hy in h_lines_y:
            page.draw_line(pymupdf.Point(SUMMARY_BOX_LEFT, hy), pymupdf.Point(SUMMARY_BOX_RIGHT, hy), color=COLOR_BLACK, width=LINE_WIDTH_THIN)

        # Vertical borders
        page.draw_line(pymupdf.Point(SUMMARY_BOX_LEFT, SUMMARY_TOP_Y), pymupdf.Point(SUMMARY_BOX_LEFT, SUMMARY_BOTTOM_Y), color=COLOR_BLACK, width=LINE_WIDTH_THIN)
        page.draw_line(pymupdf.Point(SUMMARY_BOX_RIGHT, SUMMARY_TOP_Y), pymupdf.Point(SUMMARY_BOX_RIGHT, SUMMARY_BOTTOM_Y), color=COLOR_BLACK, width=LINE_WIDTH_THIN)
        # Vertical divider between label and value
        page.draw_line(pymupdf.Point(SUMMARY_DIVIDER_X, SUMMARY_HEADER_DIVIDER_Y), pymupdf.Point(SUMMARY_DIVIDER_X, SUMMARY_BOTTOM_Y), color=COLOR_BLACK, width=LINE_WIDTH_THIN)

        # Summary rows text
        row_base_y = 131.18
        for label, attr in SUMMARY_ROWS:
            page.insert_text(pymupdf.Point(SUMMARY_LABEL_X, row_base_y), label, fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)

            # Format value
            if attr == "statement_date":
                val_str = info.statement_date
                val_right = 534.20
            elif attr == "period_covered":
                val_str = info.period_covered
                val_right = 534.55
            elif attr == "previous_balance":
                val_str = f"£{format_money(info.previous_balance)}"
                if info.previous_balance_od:
                    val_str += " OD"
                val_right = SUMMARY_VALUE_RIGHT_X
            elif attr == "paid_in":
                val_str = f"£{format_money(info.paid_in)}"
                val_right = SUMMARY_VALUE_RIGHT_X
            elif attr == "withdrawn":
                val_str = f"£{format_money(info.withdrawn)}"
                val_right = SUMMARY_VALUE_RIGHT_X
            elif attr == "new_balance":
                val_str = f"£{format_money(info.new_balance)}"
                if info.new_balance_od:
                    val_str += " OD"
                val_right = SUMMARY_VALUE_RIGHT_X
            elif attr == "bic":
                val_str = info.bic
                val_right = 534.18
            elif attr == "iban":
                val_str = info.iban
                val_right = 534.73
            else:
                val_str = ""
                val_right = SUMMARY_VALUE_RIGHT_X

            val_width = self.font_regular.text_length(val_str, 7.0)
            val_x = val_right - val_width
            page.insert_text(pymupdf.Point(val_x, row_base_y), val_str, fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
            row_base_y += SUMMARY_ROW_HEIGHT

        # 3. Banner
        b_rect = pymupdf.Rect(*BANNER_RECT)
        page.draw_rect(b_rect, color=None, fill=COLOR_BANNER_BG)

        if info.banner_type == "welcome":
            b_text = "Welcome to your NatWest Statement"
            page.insert_text(pymupdf.Point(BANNER_WELCOME_X, BANNER_WELCOME_Y), b_text, fontname=FONT_BOLD, fontsize=16.0, color=COLOR_BLACK)
        elif info.banner_type == "fscs_120k":
            t1 = "From 1st Dec 2025, under the Financial Services Compensation Scheme"
            t2 = "(FSCS), your funds are now protected up to £120,000 (previously £85,000)."
            page.insert_text(pymupdf.Point(BANNER_FSCS_LINE1_X, BANNER_FSCS_LINE1_Y), t1, fontname=FONT_BOLD, fontsize=13.0, color=COLOR_BLACK)
            page.insert_text(pymupdf.Point(BANNER_FSCS_LINE2_X, BANNER_FSCS_LINE2_Y), t2, fontname=FONT_BOLD, fontsize=13.0, color=COLOR_BLACK)
        elif info.banner_lines:
            by = BANNER_FSCS_LINE1_Y
            for bl in info.banner_lines:
                bw = self.font_bold.text_length(bl, 13.0)
                page.insert_text(pymupdf.Point((PAGE_WIDTH - bw) / 2.0, by), bl, fontname=FONT_BOLD, fontsize=13.0, color=COLOR_BLACK)
                by += 15.6

        # 4. Advice text
        notice1 = "Why file and store your statements when we can do it for you? Manage your statements online at "
        link_text = "www.natwest.com"
        notice2 = "If you have changed your address, telephone number, email address or occupation, please let us know."
        
        page.insert_text(pymupdf.Point(LEFT_MARGIN, NOTICE_LINE1_Y), notice1, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(NOTICE_LINK_X, NOTICE_LINE1_Y), link_text, fontname=FONT_BOLD, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(LEFT_MARGIN, NOTICE_LINE2_Y), notice2, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)

    def draw_table_header_bg(self, page: pymupdf.Page, top_y: float) -> None:
        """Draws grey background for transaction table header."""
        hr = pymupdf.Rect(LEFT_MARGIN, top_y, RIGHT_MARGIN, top_y + 18.00)
        page.draw_rect(hr, color=None, fill=COLOR_ZEBRA_BG)

    def draw_table_header_lines(self, page: pymupdf.Page, top_y: float) -> None:
        """Draws top and bottom horizontal lines for transaction table header."""
        bot_y = top_y + 18.00
        page.draw_line(pymupdf.Point(LEFT_MARGIN, top_y), pymupdf.Point(RIGHT_MARGIN, top_y), color=COLOR_GREY_LINE, width=LINE_WIDTH_THIN)
        page.draw_line(pymupdf.Point(LEFT_MARGIN, bot_y), pymupdf.Point(RIGHT_MARGIN, bot_y), color=COLOR_GREY_LINE, width=LINE_WIDTH_THIN)

    def draw_table_header_text(self, page: pymupdf.Page, top_y: float) -> None:
        """Draws column titles for transaction table header."""
        baseline_y = round(top_y + 11.88, 2)
        page.insert_text(pymupdf.Point(COL_HEADER_DATE_X, baseline_y), "Date", fontname=FONT_BOLD, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(COL_HEADER_DESC_X, baseline_y), "Description", fontname=FONT_BOLD, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(COL_HEADER_PAID_IN_X, baseline_y), "Paid In(£)", fontname=FONT_BOLD, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(COL_HEADER_WITHDRAWN_X, baseline_y), "Withdrawn(£)", fontname=FONT_BOLD, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(COL_HEADER_BALANCE_X, baseline_y), "Balance(£)", fontname=FONT_BOLD, fontsize=8.0, color=COLOR_BLACK)

    def draw_row_bg(self, page: pymupdf.Page, y_top: float, y_bot: float) -> None:
        """Draws zebra striping background rectangle for a single row."""
        r = pymupdf.Rect(LEFT_MARGIN, y_top, RIGHT_MARGIN, y_bot)
        page.draw_rect(r, color=None, fill=COLOR_ZEBRA_BG)

    def draw_row_line(self, page: pymupdf.Page, y_bot: float) -> None:
        """Draws horizontal divider line at bottom of row."""
        page.draw_line(pymupdf.Point(LEFT_MARGIN, y_bot), pymupdf.Point(RIGHT_MARGIN, y_bot), color=COLOR_GREY_LINE, width=LINE_WIDTH_THIN)

    def draw_row_text(self, page: pymupdf.Page, item: Dict[str, Any]) -> None:
        """Draws date, description lines, amounts, and OD indicators for a row."""
        y_top = item["y_top"]
        txn: Transaction = item["txn"]
        lines: List[str] = item["lines"]

        base_y_first = round(y_top + TXN_BASELINE_OFFSET, 2)
        if txn.date:
            page.insert_text(pymupdf.Point(COL_DATE_X, base_y_first), txn.date, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)

        curr_y = base_y_first
        for line in lines:
            page.insert_text(pymupdf.Point(COL_DESC_X, curr_y), line, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)
            curr_y += 9.60

        base_y_last = round(base_y_first + (len(lines) - 1) * 9.60, 2)

        if txn.paid_in is not None:
            s_pi = format_money(txn.paid_in)
            w_pi = self.font_regular.text_length(s_pi, 8.0)
            page.insert_text(pymupdf.Point(round(COL_PAID_IN_RIGHT - w_pi, 2), base_y_last), s_pi, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)

        if txn.withdrawn is not None:
            s_w = format_money(txn.withdrawn)
            w_w = self.font_regular.text_length(s_w, 8.0)
            page.insert_text(pymupdf.Point(round(COL_WITHDRAWN_RIGHT - w_w, 2), base_y_last), s_w, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)

        if txn.balance is not None:
            s_b = format_money(txn.balance)
            w_b = self.font_regular.text_length(s_b, 8.0)
            page.insert_text(pymupdf.Point(round(COL_BALANCE_RIGHT - w_b, 2), base_y_last), s_b, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)

        if txn.is_od:
            page.insert_text(pymupdf.Point(COL_OD_X, base_y_last), "OD", fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)

    def draw_brought_forward_text(
        self,
        page: pymupdf.Page,
        y_top: float,
        balance: Optional[Any],
        is_od: bool
    ) -> None:
        """Draws the Brought Forward text and balance."""
        base_y = round(y_top + TXN_BASELINE_OFFSET, 2)
        page.insert_text(pymupdf.Point(COL_DESC_X, base_y), "BROUGHT FORWARD", fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)

        if balance is not None:
            s_b = format_money(balance)
            w_b = self.font_regular.text_length(s_b, 8.0)
            page.insert_text(pymupdf.Point(round(COL_BALANCE_RIGHT - w_b, 2), base_y), s_b, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)

        if is_od:
            page.insert_text(pymupdf.Point(COL_OD_X, base_y), "OD", fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)

    def draw_table_vertical_borders(self, page: pymupdf.Page, top_y: float, bot_y: float) -> None:
        """Draws left and right grey border lines enclosing the transaction table."""
        page.draw_line(pymupdf.Point(57.06, top_y), pymupdf.Point(57.06, bot_y), color=COLOR_GREY_LINE, width=LINE_WIDTH_THIN)
        page.draw_line(pymupdf.Point(538.19, top_y), pymupdf.Point(538.19, bot_y), color=COLOR_GREY_LINE, width=LINE_WIDTH_THIN)

    def draw_debit_interest_box(self, page: pymupdf.Page, top_y: float, info: StatementInfo) -> None:
        """Draws Debit interest details box immediately following transactions."""
        h_top = top_y
        h_bot = top_y + DEBIT_HEADER_HEIGHT  # 18.00 pt
        box_bot = h_bot + DEBIT_CONTENT_HEIGHT  # 20.62 pt

        # Header background & border
        hr = pymupdf.Rect(DEBIT_BOX_LEFT, h_top, DEBIT_BOX_RIGHT, h_bot)
        page.draw_rect(hr, color=COLOR_GREY_LINE, fill=COLOR_ZEBRA_BG, width=LINE_WIDTH_THIN)

        # Header text
        page.insert_text(pymupdf.Point(59.69, h_top + 12.60), "Debit interest details", fontname=FONT_BOLD, fontsize=9.0, color=COLOR_BLACK)

        # Content outer border (sides and bottom)
        page.draw_line(pymupdf.Point(DEBIT_BOX_LEFT, h_bot), pymupdf.Point(DEBIT_BOX_LEFT, box_bot), color=COLOR_GREY_LINE, width=LINE_WIDTH_THIN)
        page.draw_line(pymupdf.Point(DEBIT_BOX_RIGHT, h_bot), pymupdf.Point(DEBIT_BOX_RIGHT, box_bot), color=COLOR_GREY_LINE, width=LINE_WIDTH_THIN)
        page.draw_line(pymupdf.Point(LEFT_MARGIN, box_bot), pymupdf.Point(RIGHT_MARGIN, box_bot), color=COLOR_GREY_LINE, width=LINE_WIDTH_THIN)

        # Row 1: Overdraft Limit
        y_row1 = h_bot + 7.70
        page.insert_text(pymupdf.Point(DEBIT_LABEL_X, y_row1), "Overdraft Limit", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(DEBIT_VALUE_X, y_row1), info.overdraft_limit, fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)

        # Row 2: Overdraft Rate
        y_row2 = h_bot + 17.30
        page.insert_text(pymupdf.Point(DEBIT_LABEL_X, y_row2), "Overdraft Rate", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(DEBIT_UNARRANGED_X, y_row2), "UNARRANGED", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        rate_val = info.overdraft_rate.replace("UNARRANGED", "").strip()
        page.insert_text(pymupdf.Point(DEBIT_VALUE_X, y_row2), rate_val, fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)

    def draw_terms_boxes(self, page: pymupdf.Page, top_y: float, info: StatementInfo) -> None:
        """Draws the Interest on overdrawn balances table and Overdraft Arrangements box."""
        # Box 1: Interest (variable)
        b1_top = top_y
        b1_bot = b1_top + 148.09  # 102.03 to 250.12

        # Header 1: y = b1_top to b1_top + 18.00
        h1_bot = b1_top + 18.00
        hr1 = pymupdf.Rect(LEFT_MARGIN, b1_top, RIGHT_MARGIN, h1_bot)
        page.draw_rect(hr1, color=COLOR_GREY_LINE, fill=COLOR_ZEBRA_BG, width=LINE_WIDTH_THIN)
        page.insert_text(pymupdf.Point(59.69, b1_top + 12.60), "Interest (variable) you currently pay us on overdrawn balances", fontname=FONT_BOLD, fontsize=10.0, color=COLOR_BLACK)

        # Content 1
        page.insert_text(pymupdf.Point(59.69, b1_top + 28.50), "When you stay within your arranged overdraft limit", fontname=FONT_BOLD, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.69, b1_top + 38.10), "Amount Account overdrawn by:", fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.69, b1_top + 50.11), "Over £0", fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(379.46, b1_top + 50.11), info.interest_nar, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(482.39, b1_top + 50.11), info.interest_ear, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)

        page.insert_text(pymupdf.Point(59.69, b1_top + 61.12), "When you go over your arranged overdraft limit", fontname=FONT_BOLD, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.69, b1_top + 70.72), "Rate that applies on the amount:", fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.69, b1_top + 82.72), "Up to your arranged limit", fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(379.46, b1_top + 82.72), info.interest_nar, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(482.39, b1_top + 82.72), info.interest_ear, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.69, b1_top + 92.32), "Above your arranged limit", fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(379.46, b1_top + 92.32), info.interest_nar, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(482.39, b1_top + 92.32), info.interest_ear, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)

        page.insert_text(pymupdf.Point(59.69, b1_top + 103.33), "When you do not have an arranged overdraft limit", fontname=FONT_BOLD, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.69, b1_top + 112.93), "Applicable rate on full amount", fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(379.46, b1_top + 112.93), info.interest_nar, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(482.39, b1_top + 112.93), info.interest_ear, fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)

        # Header 2
        h2_top = b1_top + 117.67
        h2_bot = h2_top + 18.00
        hr2 = pymupdf.Rect(LEFT_MARGIN, h2_top, RIGHT_MARGIN, h2_bot)
        page.draw_rect(hr2, color=COLOR_GREY_LINE, fill=COLOR_ZEBRA_BG, width=LINE_WIDTH_THIN)
        page.insert_text(pymupdf.Point(59.69, h2_top + 12.60), "Interest (variable) we currently pay you on your credit balance", fontname=FONT_BOLD, fontsize=10.0, color=COLOR_BLACK)

        # Credit balance content
        page.insert_text(pymupdf.Point(59.69, h2_bot + 9.09), "We do not pay credit interest on this account.", fontname=FONT_REGULAR, fontsize=8.0, color=COLOR_BLACK)

        # Outer border of Box 1 (grey)
        page.draw_line(pymupdf.Point(57.06, b1_top), pymupdf.Point(57.06, b1_bot), color=COLOR_GREY_LINE, width=LINE_WIDTH_THIN)
        page.draw_line(pymupdf.Point(538.19, b1_top), pymupdf.Point(538.19, b1_bot), color=COLOR_GREY_LINE, width=LINE_WIDTH_THIN)
        page.draw_line(pymupdf.Point(LEFT_MARGIN, b1_bot), pymupdf.Point(RIGHT_MARGIN, b1_bot), color=COLOR_GREY_LINE, width=LINE_WIDTH_THIN)

        # Box 2: Overdraft Arrangements (black lines)
        b2_top = b1_bot
        b2_bot = b2_top + 107.88  # 250.12 to 358.00
        page.draw_line(pymupdf.Point(LEFT_MARGIN, b2_top), pymupdf.Point(RIGHT_MARGIN, b2_top), color=COLOR_BLACK, width=LINE_WIDTH_THIN)
        page.draw_line(pymupdf.Point(LEFT_MARGIN, b2_bot), pymupdf.Point(RIGHT_MARGIN, b2_bot), color=COLOR_BLACK, width=LINE_WIDTH_THIN)
        page.draw_line(pymupdf.Point(57.06, b2_top), pymupdf.Point(57.06, b2_bot), color=COLOR_BLACK, width=LINE_WIDTH_THIN)
        page.draw_line(pymupdf.Point(538.20, b2_top), pymupdf.Point(538.20, b2_bot), color=COLOR_BLACK, width=LINE_WIDTH_THIN)

        # Overdraft Arrangements text
        page.insert_text(pymupdf.Point(59.52, b2_top + 9.56), "Overdraft Arrangements", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, b2_top + 20.79), "For charging periods starting on or after 18th October 2023, we reduced unpaid transaction fees from £2.15 to £1.55 for personal accounts. For more", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, b2_top + 29.19), "information please go to natwest.com/current-accounts/rates-and-charges.html.", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, b2_top + 37.59), "Any overdraft related charges will be notified to you in your 'Pre Advice of Interest and Charges'. For personal accounts, we will not charge you more", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, b2_top + 45.99), "than £19.40 in a monthly charging period for an unarranged overdraft or any unpaid transactions. For charging periods starting on or after 18th", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, b2_top + 54.39), "October 2023, this will be reduced to £18.80 in a monthly charging period.", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)

        page.insert_text(pymupdf.Point(59.52, b2_top + 62.79), "NAR", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(74.88, b2_top + 62.79), " - the Nominal Annual Rate is the annual rate of interest you'll pay on your overdraft. It doesn't take into account that you'll pay interest on any", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, b2_top + 71.19), "interest that has been added to your overdraft balance in the previous month.", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)

        page.insert_text(pymupdf.Point(59.52, b2_top + 79.59), "EAR", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(73.44, b2_top + 79.59), " - the Effective Annual Rate is the real cost of an overdraft shown as a yearly rate, which takes into account how often we charge interest to the", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, b2_top + 87.99), "account, if this applies.", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)

        page.insert_text(pymupdf.Point(59.52, b2_top + 96.39), "AER", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(73.44, b2_top + 96.39), " - the Annual Equivalent Rate is used for accounts where you earn interest, if this applies. It shows what the gross interest rate would be if we paid it", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, b2_top + 104.79), "to the account every year and you then received interest as part of the account balance.", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)

    def draw_back_page_content(self, page: pymupdf.Page, top_y: float, bot_y: float, info: StatementInfo) -> None:
        """Draws the final back page (Take control of your finances, contact info, FSCS, Dispute, Braille)."""
        # Outer border (black)
        page.draw_line(pymupdf.Point(LEFT_MARGIN, top_y), pymupdf.Point(RIGHT_MARGIN, top_y), color=COLOR_BLACK, width=LINE_WIDTH_THIN)
        page.draw_line(pymupdf.Point(LEFT_MARGIN, bot_y), pymupdf.Point(RIGHT_MARGIN, bot_y), color=COLOR_BLACK, width=LINE_WIDTH_THIN)
        page.draw_line(pymupdf.Point(57.06, top_y), pymupdf.Point(57.06, bot_y), color=COLOR_BLACK, width=LINE_WIDTH_THIN)
        page.draw_line(pymupdf.Point(538.20, top_y), pymupdf.Point(538.20, bot_y), color=COLOR_BLACK, width=LINE_WIDTH_THIN)

        # Internal dividers
        page.draw_line(pymupdf.Point(297.63, 87.86), pymupdf.Point(297.63, 169.12), color=COLOR_BLACK, width=LINE_WIDTH_THIN)
        for y_div in [169.12, 216.79, 256.39, 336.24, 440.06, 512.92]:
            page.draw_line(pymupdf.Point(LEFT_MARGIN, y_div), pymupdf.Point(RIGHT_MARGIN, y_div), color=COLOR_BLACK, width=LINE_WIDTH_THIN)

        # Section 1 Left: Take control of your finances
        page.insert_text(pymupdf.Point(59.52, 97.41), "Take control of your finances", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 105.81), "Stay on top of your finances with our digital banking services.", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 114.21), "To apply, visit", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 122.61), "www.natwest.com/mobile", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 131.01), "or to register for ", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(112.08, 131.01), "Online Banking", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(162.96, 131.01), ", visit", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 139.41), "www.natwest.com/online", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 147.81), "App is available to personal and business customers aged 11+ using", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 156.21), "compatible iOS and Android devices and a UK or international mobile in", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 164.62), "specific countries", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)

        # Section 1 Right: Switching to paperless statements
        page.insert_text(pymupdf.Point(300.46, 97.41), "Switching to paperless statements", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(300.46, 105.81), "By switching to paperless statements if applicable, you could cut down on", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(300.46, 114.21), "the clutter and reduce paper waste.", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(300.46, 122.61), "For more information, visit", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(300.46, 131.01), "www.natwest.com/paperless", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(300.46, 139.41), "You can change your paperless preferences in ", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(447.34, 139.41), "Online Banking", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(498.22, 139.41), ",", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(300.46, 147.82), "by selecting the ", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(351.10, 147.82), "Paperless Settings", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(412.54, 147.82), " option", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)

        # Section 2: Need help with your finances
        page.insert_text(pymupdf.Point(59.52, 178.68), "Need help with your finances", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 187.08), "Whether you want to set up a savings goal to fund your dreams or make a financial plan for the future, we're here to help with our free financial health", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 195.48), "check.", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 203.88), "To find out more visit:", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 212.28), "www.natwest.com/financial-health-check.html", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)

        # Section 3: Statement Abbreviations
        page.insert_text(pymupdf.Point(59.69, 226.51), "Statement Abbreviations", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.69, 234.91), "N-S TRN FEE = Non Sterling Transaction Fee", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.69, 243.31), "VRATE = Variable Payment Scheme Exchange Rate", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.69, 251.71), "OD = Overdrawn", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)

        # Section 4: How to contact us
        page.insert_text(pymupdf.Point(59.52, 265.94), "How to contact us", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 274.34), "Message Us via the mobile app", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 282.74), "Ask Cora, our digital assistant at:", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(178.57, 282.74), "www.natwest.com", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 291.14), "24hr Lost/Stolen Cards:", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(178.57, 291.14), "0370 600 0459", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 299.54), "Telephone Banking 8am-8pm:", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(178.57, 299.54), "03457 888 444", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 307.94), "To register for Telephone Banking:", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(178.57, 307.94), "03458 351 251", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 316.34), "24hr Business Telephone Banking:", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(178.57, 316.34), "03457 114 477", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 324.74), "To use Relay UK add ", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(125.04, 324.74), "18001", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(144.24, 324.74), " in front of the numbers above.", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 333.15), "Branch Address: ", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(113.28, 333.15), info.branch_address, fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)

        # Section 5: Important information about compensation arrangements
        page.insert_text(pymupdf.Point(59.52, 345.79), "Important information about compensation arrangements", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 354.19), "Your deposit is eligible for protection under the Financial Services Compensation Scheme (FSCS).", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 365.42), "Your eligible deposits with National Westminster Bank plc are protected by the Financial Services Compensation Scheme. This means that all deposits", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 373.82), "with one or more of  NatWest, NatWest Premier, Ulster Bank, NatWest Boxed and Mettle are covered under the same FSCS limit.", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 385.05), "If you receive paper statements, a FSCS Information Sheet and list of exclusions will be provided to you on an annual basis.", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 396.28), "If you receive paperless statements, you can access the FSCS Information Sheet and list of exclusions:", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 404.68), "www.natwest.com/fscs-information-sheet", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 415.91), "If you can't open this link, please type the above URL into your web browser (ideally from a secure device in a private location).", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 427.14), "For further information about the compensation provided by the FSCS, refer to the website:", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 435.54), "www.FSCS.org.uk", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)

        # Section 6: Dispute Resolution
        page.insert_text(pymupdf.Point(59.52, 449.61), "Dispute Resolution", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 458.01), "If you have a problem with your agreement, please try to resolve it with us in the first instance. If you are not happy with the way in which we handled", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 466.41), "your complaint or the result, you may be able to complain to the Financial Ombudsman Service. If you do not take up your problem with us first you will", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 474.81), "not be entitled to complain to the Ombudsman. We can provide details of how to contact the Ombudsman.", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(59.52, 483.21), "If you need to contact us about a complaint, you can:", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)

        # Bullet 1
        page.insert_text(pymupdf.Point(59.52, 491.61), "●", fontname=FONT_ARIAL, fontsize=6.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(68.02, 491.61), "Message Us via the mobile app", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)

        # Bullet 2
        page.insert_text(pymupdf.Point(59.52, 500.01), "●", fontname=FONT_ARIAL, fontsize=6.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(68.02, 500.01), "Visit ", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(85.03, 500.01), "www.natwest.com/complaints", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)

        # Bullet 3
        page.insert_text(pymupdf.Point(59.52, 508.41), "●", fontname=FONT_ARIAL, fontsize=6.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(68.02, 508.41), "Telephone 03457 888 444 (to use Relay UK add ", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(215.38, 508.41), "18001", fontname=FONT_BOLD, fontsize=7.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(234.58, 508.41), " in front of the number)", fontname=FONT_REGULAR, fontsize=7.0, color=COLOR_BLACK)

        # Braille notice
        page.insert_text(pymupdf.Point(104.07, 529.37), "For a Braille, large print or audio versions of your statement", fontname=FONT_BOLD, fontsize=14.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(146.07, 546.17), "call 03457 888 444 or contact your local branch", fontname=FONT_BOLD, fontsize=14.0, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(132.75, 562.97), "(to use Relay UK add 18001 in front of the number).", fontname=FONT_BOLD, fontsize=14.0, color=COLOR_BLACK)

    def render_statement(self, statement: Statement, page_plans: List[Dict[str, Any]]) -> pymupdf.Document:
        """Renders the complete multipage PDF document according to pagination plan."""
        doc = pymupdf.open()

        for plan in page_plans:
            page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
            self._setup_page(page)

            # 1. Top header (labels, values, logo)
            self.draw_top_header(page, statement.statement_info, plan["page_str"])

            ptype = plan["page_type"]

            if ptype == "page1":
                self.draw_page1_summary(page, statement.statement_info)

                # 1. Backgrounds first
                self.draw_table_header_bg(page, plan["table_top"])
                for idx, item in enumerate(plan["txns"]):
                    if idx % 2 == 1:
                        self.draw_row_bg(page, item["y_top"], item["y_bottom"])

                # 2. Lines second (all lines drawn on top of fills so thickness is never compromised)
                self.draw_table_header_lines(page, plan["table_top"])
                for item in plan["txns"]:
                    self.draw_row_line(page, item["y_bottom"])
                self.draw_table_vertical_borders(page, plan["table_top"], plan["table_bottom"])

                # 3. Text third
                self.draw_table_header_text(page, plan["table_top"])
                for item in plan["txns"]:
                    self.draw_row_text(page, item)

            elif ptype == "continuation":
                bf = plan["bf_row"]

                # 1. Backgrounds first
                self.draw_table_header_bg(page, plan["table_top"])
                for idx, item in enumerate(plan["txns"]):
                    if idx % 2 == 0:
                        self.draw_row_bg(page, item["y_top"], item["y_bottom"])

                # 2. Lines second
                self.draw_table_header_lines(page, plan["table_top"])
                self.draw_row_line(page, bf["y_bottom"])
                for item in plan["txns"]:
                    self.draw_row_line(page, item["y_bottom"])
                self.draw_table_vertical_borders(page, plan["table_top"], plan["table_bottom"])

                # 3. Text third
                self.draw_table_header_text(page, plan["table_top"])
                self.draw_brought_forward_text(page, bf["y_top"], bf["balance"], bf["is_od"])
                for item in plan["txns"]:
                    self.draw_row_text(page, item)

                if plan.get("has_debit_box"):
                    self.draw_debit_interest_box(page, plan["debit_box_top"], statement.statement_info)

                if plan.get("has_terms_box"):
                    self.draw_terms_boxes(page, plan["terms_box_top"], statement.statement_info)

            elif ptype == "terms":
                if plan.get("has_debit_box"):
                    self.draw_debit_interest_box(page, plan["debit_box_top"], statement.statement_info)
                self.draw_terms_boxes(page, plan["terms_box_top"], statement.statement_info)

            elif ptype == "back":
                self.draw_back_page_content(page, plan["box_top"], plan["box_bottom"], statement.statement_info)

            # Footer is drawn at the END of the content stream so OCR/screen readers read content first
            self.draw_footer(page, statement.statement_info)

        return doc
