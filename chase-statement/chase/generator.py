"""
Chase Bank Statement PDF Generator (Pixel-Perfect)
Produces identical statements matching official Chase UK mobile exports.
"""

import os
import pymupdf
from decimal import Decimal
from typing import List

from chase.models import StatementData, Transaction
from chase.engine import process_financials, paginate_statement, format_currency, PageLayout
from chase.constants import (
    PAGE_WIDTH, PAGE_HEIGHT, LEFT_MARGIN, RIGHT_MARGIN,
    COLOR_BLACK, COLOR_BALANCE, COLOR_SUBTYPE_GRAY, COLOR_CHASE_BLUE, COLOR_LINK_UNDERLINE,
    FONT_REGULAR_PATH, FONT_MEDIUM_PATH, FONT_BOLD_PATH, FONT_LEGAL_BOLD_PATH,
    FONT_NAME_REGULAR, FONT_NAME_MEDIUM, FONT_NAME_BOLD, FONT_NAME_LEGAL_BOLD,
    LOGO_IMAGE_PATH, LOGO_BBOX,
    SUPPORT_START_X, SUPPORT_LINE_1_Y, SUPPORT_LINE_2_Y, SUPPORT_LINE_3_Y, SUPPORT_LINE_4_Y, SUPPORT_LINE_5_Y,
    ADDRESS_START_X, ADDRESS_NAME_Y, ADDRESS_LINE_START_Y, ADDRESS_LINE_STEP,
    TITLE_FONT_SIZE, TITLE_PAGE_1_ORIGIN, TITLE_CONT_ORIGIN,
    ACC_NUM_LABEL_P1_ORIGIN, ACC_NUM_LABEL_CONT_ORIGIN, RIGHT_EDGE_ACCOUNT_NUM,
    SORT_CODE_LABEL_P1_ORIGIN, SORT_CODE_LABEL_CONT_ORIGIN, RIGHT_EDGE_SORT_CODE,
    ACCOUNT_DETAILS_LABEL_SIZE, ACCOUNT_DETAILS_VALUE_SIZE,
    PERIOD_FONT_SIZE, PERIOD_PAGE_1_ORIGIN, PERIOD_CONT_ORIGIN,
    LINE_P1_SUMMARY_TOP_Y, LINE_P1_SUMMARY_TOP_WIDTH,
    LINE_P1_TABLE_HEADER_Y, LINE_P1_TABLE_HEADER_WIDTH,
    LINE_CONT_TABLE_TOP_Y, LINE_CONT_TABLE_TOP_WIDTH,
    LINE_CONT_TABLE_HEADER_Y, LINE_CONT_TABLE_HEADER_WIDTH,
    SUMMARY_LABELS_Y, SUMMARY_OPERATORS_Y, SUMMARY_VALUES_Y,
    SUMMARY_LABEL_OPENING_X, SUMMARY_RIGHT_OPENING,
    SUMMARY_OP_PLUS_X, SUMMARY_LABEL_MONEY_IN_X, SUMMARY_RIGHT_MONEY_IN,
    SUMMARY_OP_MINUS_X, SUMMARY_LABEL_MONEY_OUT_X, SUMMARY_RIGHT_MONEY_OUT,
    SUMMARY_OP_EQUAL_X, SUMMARY_LABEL_CLOSING_X, SUMMARY_RIGHT_CLOSING,
    COL_DATE_X, COL_DETAILS_X, COL_AMOUNT_HEADER_RIGHT_EDGE, COL_BALANCE_HEADER_RIGHT_EDGE,
    COL_AMOUNT_RIGHT_EDGE, COL_BALANCE_RIGHT_EDGE,
    TABLE_HEADER_P1_Y, TABLE_HEADER_CONT_Y,
    P1_OPENING_BALANCE_Y, P1_FIRST_TRANSACTION_Y, ROW_HEIGHT_STEP,
    CONT_FIRST_TRANSACTION_Y, TX_DESCRIPTION_OFFSET_Y, TX_SUBTYPE_OFFSET_Y,
    LEGAL_HEADER_Y, LEGAL_HEADER_LINE_Y, LEGAL_HEADER_LINE_WIDTH,
    LEGAL_PARA_1_L1_Y, LEGAL_PARA_1_L2_Y,
    LEGAL_SUBTITLE_FX_Y, LEGAL_PARA_FX_Y,
    LEGAL_SUBTITLE_INTEREST_Y, LEGAL_PARA_INTEREST_L1_Y, LEGAL_PARA_INTEREST_L2_Y,
    LEGAL_DIVIDER_LINE_Y, LEGAL_DIVIDER_LINE_WIDTH,
    LEGAL_FSCS_TITLE_Y, LEGAL_FSCS_L1_Y, LEGAL_FSCS_L2_Y,
    LEGAL_FSCS_LINK_X, LEGAL_FSCS_LINK_UNDERLINE_Y, LEGAL_FSCS_LINK_UNDERLINE_X1, LEGAL_FSCS_LINK_UNDERLINE_WIDTH,
    LEGAL_REG_L1_Y, LEGAL_REG_L2_Y, LEGAL_REG_L3_Y, LEGAL_REG_L4_Y,
    FOOTER_PAGE_NUM_Y_DEFAULT, FOOTER_PAGE_NUM_Y_LAST, FOOTER_PAGE_NUM_RIGHT_EDGE
)


class ChaseStatementGenerator:
    def __init__(self):
        # Load fonts for precise length calculations
        self.font_reg = pymupdf.Font(fontfile=FONT_REGULAR_PATH)
        self.font_med = pymupdf.Font(fontfile=FONT_MEDIUM_PATH)
        self.font_bold = pymupdf.Font(fontfile=FONT_BOLD_PATH)

    def _setup_page(self, doc: pymupdf.Document) -> pymupdf.Page:
        page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
        page.insert_font(fontname=FONT_NAME_REGULAR, fontfile=FONT_REGULAR_PATH)
        page.insert_font(fontname=FONT_NAME_BOLD, fontfile=FONT_BOLD_PATH)
        page.insert_font(fontname=FONT_NAME_LEGAL_BOLD, fontfile=FONT_LEGAL_BOLD_PATH)
        return page

    def _draw_logo(self, page: pymupdf.Page):
        """Draw the Chase brand logo at the exact top-left bbox."""
        rect = pymupdf.Rect(LOGO_BBOX)
        page.insert_image(rect, filename=LOGO_IMAGE_PATH)

    def _draw_support_box(self, page: pymupdf.Page):
        """Draw top-right support / contact information block (Page 1)."""
        # Line 1
        page.insert_text(
            pymupdf.Point(SUPPORT_START_X, SUPPORT_LINE_1_Y),
            "The best way to call or chat with us is via the",
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
        )
        # Line 2: "`Support` section of the Chase app."
        page.insert_text(
            pymupdf.Point(SUPPORT_START_X, SUPPORT_LINE_2_Y),
            "`Support`",
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_CHASE_BLUE
        )
        page.insert_text(
            pymupdf.Point(416.00, SUPPORT_LINE_2_Y),
            " section of the Chase app.",
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
        )
        # Line 3: "Alternatively, you can call on 0800 376 3333"
        page.insert_text(
            pymupdf.Point(SUPPORT_START_X, SUPPORT_LINE_3_Y),
            "Alternatively, you can call on ",
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(489.70, SUPPORT_LINE_3_Y),
            "0800 376 3333",
            fontname=FONT_NAME_BOLD, fontsize=8.0, color=COLOR_BLACK
        )
        # Line 4: "(or +44 203 493 0829 if you're abroad) or write"
        page.insert_text(
            pymupdf.Point(SUPPORT_START_X, SUPPORT_LINE_4_Y),
            "(or ",
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(394.50, SUPPORT_LINE_4_Y),
            "+44 203 493 0829",
            fontname=FONT_NAME_BOLD, fontsize=8.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(460.10, SUPPORT_LINE_4_Y),
            " if you're abroad) or write",
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
        )
        # Line 5: "to us at PO Box 17507, Edinburgh, EH12 1PX"
        page.insert_text(
            pymupdf.Point(SUPPORT_START_X, SUPPORT_LINE_5_Y),
            "to us at PO Box 17507, Edinburgh, EH12 1PX",
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
        )

    def _draw_customer_address(self, page: pymupdf.Page, data: StatementData):
        """Draw recipient name and address lines (Page 1)."""
        # Recipient Name (Bold)
        page.insert_text(
            pymupdf.Point(ADDRESS_START_X, ADDRESS_NAME_Y),
            data.customer_address.recipient_name,
            fontname=FONT_NAME_BOLD, fontsize=8.0, color=COLOR_BLACK
        )
        # Address Lines (Regular)
        curr_y = ADDRESS_LINE_START_Y
        for line in data.customer_address.lines:
            page.insert_text(
                pymupdf.Point(ADDRESS_START_X, curr_y),
                line,
                fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
            )
            curr_y += ADDRESS_LINE_STEP

    def _draw_account_header(self, page: pymupdf.Page, data: StatementData, is_first_page: bool):
        """Draw statement title, account number, sort code, and period."""
        # Statement Title
        title_origin = TITLE_PAGE_1_ORIGIN if is_first_page else TITLE_CONT_ORIGIN
        title_text = f"{data.account_holder}'s Account statement"
        page.insert_text(
            pymupdf.Point(title_origin[0], title_origin[1]),
            title_text,
            fontname=FONT_NAME_BOLD, fontsize=TITLE_FONT_SIZE, color=COLOR_BLACK
        )

        # Account number
        acc_lbl_origin = ACC_NUM_LABEL_P1_ORIGIN if is_first_page else ACC_NUM_LABEL_CONT_ORIGIN
        page.insert_text(
            pymupdf.Point(acc_lbl_origin[0], acc_lbl_origin[1]),
            "Account number:",
            fontname=FONT_NAME_BOLD, fontsize=ACCOUNT_DETAILS_LABEL_SIZE, color=COLOR_BLACK
        )
        acc_val = data.account_details.account_number
        acc_val_x = RIGHT_EDGE_ACCOUNT_NUM - self.font_reg.text_length(acc_val, fontsize=ACCOUNT_DETAILS_VALUE_SIZE)
        page.insert_text(
            pymupdf.Point(acc_val_x, acc_lbl_origin[1]),
            acc_val,
            fontname=FONT_NAME_REGULAR, fontsize=ACCOUNT_DETAILS_VALUE_SIZE, color=COLOR_BLACK
        )

        # Sort code
        sc_lbl_origin = SORT_CODE_LABEL_P1_ORIGIN if is_first_page else SORT_CODE_LABEL_CONT_ORIGIN
        page.insert_text(
            pymupdf.Point(sc_lbl_origin[0], sc_lbl_origin[1]),
            "Sort code:",
            fontname=FONT_NAME_BOLD, fontsize=ACCOUNT_DETAILS_LABEL_SIZE, color=COLOR_BLACK
        )
        sc_val = data.account_details.sort_code
        sc_val_x = RIGHT_EDGE_SORT_CODE - self.font_reg.text_length(sc_val, fontsize=ACCOUNT_DETAILS_VALUE_SIZE)
        page.insert_text(
            pymupdf.Point(sc_val_x, sc_lbl_origin[1]),
            sc_val,
            fontname=FONT_NAME_REGULAR, fontsize=ACCOUNT_DETAILS_VALUE_SIZE, color=COLOR_BLACK
        )

        # Statement Period
        period_origin = PERIOD_PAGE_1_ORIGIN if is_first_page else PERIOD_CONT_ORIGIN
        page.insert_text(
            pymupdf.Point(period_origin[0], period_origin[1]),
            data.period,
            fontname=FONT_NAME_REGULAR, fontsize=PERIOD_FONT_SIZE, color=COLOR_BLACK
        )

    def _draw_summary_box(self, page: pymupdf.Page, data: StatementData):
        """Draw opening balance, money in, money out, and closing balance summary (Page 1)."""
        sym = data.currency_symbol

        # Top border line
        page.draw_line(
            pymupdf.Point(LEFT_MARGIN, LINE_P1_SUMMARY_TOP_Y),
            pymupdf.Point(RIGHT_MARGIN, LINE_P1_SUMMARY_TOP_Y),
            color=COLOR_BLACK, width=LINE_P1_SUMMARY_TOP_WIDTH
        )

        # Labels (9.0pt Bold)
        page.insert_text(
            pymupdf.Point(SUMMARY_LABEL_OPENING_X, SUMMARY_LABELS_Y),
            "Opening balance",
            fontname=FONT_NAME_BOLD, fontsize=9.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(SUMMARY_OP_PLUS_X, SUMMARY_OPERATORS_Y),
            "+",
            fontname=FONT_NAME_REGULAR, fontsize=9.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(SUMMARY_LABEL_MONEY_IN_X, SUMMARY_LABELS_Y),
            "Money in",
            fontname=FONT_NAME_BOLD, fontsize=9.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(SUMMARY_OP_MINUS_X, SUMMARY_OPERATORS_Y),
            "-",
            fontname=FONT_NAME_BOLD, fontsize=9.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(SUMMARY_LABEL_MONEY_OUT_X, SUMMARY_LABELS_Y),
            "Money out",
            fontname=FONT_NAME_BOLD, fontsize=9.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(SUMMARY_OP_EQUAL_X, SUMMARY_OPERATORS_Y),
            "=",
            fontname=FONT_NAME_BOLD, fontsize=9.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(SUMMARY_LABEL_CLOSING_X, SUMMARY_LABELS_Y),
            "Closing balance",
            fontname=FONT_NAME_BOLD, fontsize=9.0, color=COLOR_BLACK
        )

        # Values (8.0pt Regular, right-aligned to exact label edges)
        open_val_str = format_currency(data.summary.opening_balance, symbol=sym, is_balance=True)
        open_val_x = SUMMARY_RIGHT_OPENING - self.font_reg.text_length(open_val_str, fontsize=8.0)
        page.insert_text(
            pymupdf.Point(open_val_x, SUMMARY_VALUES_Y),
            open_val_str,
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
        )

        in_val_str = format_currency(data.summary.money_in, symbol=sym, is_balance=True)
        in_val_x = SUMMARY_RIGHT_MONEY_IN - self.font_reg.text_length(in_val_str, fontsize=8.0)
        page.insert_text(
            pymupdf.Point(in_val_x, SUMMARY_VALUES_Y),
            in_val_str,
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
        )

        out_val_str = format_currency(data.summary.money_out, symbol=sym, is_balance=True)
        out_val_x = SUMMARY_RIGHT_MONEY_OUT - self.font_reg.text_length(out_val_str, fontsize=8.0)
        page.insert_text(
            pymupdf.Point(out_val_x, SUMMARY_VALUES_Y),
            out_val_str,
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
        )

        close_val_str = format_currency(data.summary.closing_balance, symbol=sym, is_balance=True)
        close_val_x = SUMMARY_RIGHT_CLOSING - self.font_reg.text_length(close_val_str, fontsize=8.0)
        page.insert_text(
            pymupdf.Point(close_val_x, SUMMARY_VALUES_Y),
            close_val_str,
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
        )

    def _draw_table_headers(self, page: pymupdf.Page, is_first_page: bool):
        """Draw column headers: Date, Transaction details, Amount, Balance."""
        header_y = TABLE_HEADER_P1_Y if is_first_page else TABLE_HEADER_CONT_Y

        # Date
        page.insert_text(
            pymupdf.Point(COL_DATE_X, header_y),
            "Date",
            fontname=FONT_NAME_BOLD, fontsize=9.0, color=COLOR_BLACK
        )
        # Transaction details
        page.insert_text(
            pymupdf.Point(COL_DETAILS_X, header_y),
            "Transaction details",
            fontname=FONT_NAME_BOLD, fontsize=9.0, color=COLOR_BLACK
        )
        # Amount (right-aligned)
        amt_header = "Amount"
        amt_x = COL_AMOUNT_HEADER_RIGHT_EDGE - self.font_bold.text_length(amt_header, fontsize=9.0)
        page.insert_text(
            pymupdf.Point(amt_x, header_y),
            amt_header,
            fontname=FONT_NAME_BOLD, fontsize=9.0, color=COLOR_BLACK
        )
        # Balance (right-aligned)
        bal_header = "Balance"
        bal_x = COL_BALANCE_HEADER_RIGHT_EDGE - self.font_bold.text_length(bal_header, fontsize=9.0)
        page.insert_text(
            pymupdf.Point(bal_x, header_y),
            bal_header,
            fontname=FONT_NAME_BOLD, fontsize=9.0, color=COLOR_BLACK
        )

        # Underline below headers
        line_y = LINE_P1_TABLE_HEADER_Y if is_first_page else LINE_CONT_TABLE_HEADER_Y
        page.draw_line(
            pymupdf.Point(LEFT_MARGIN, line_y),
            pymupdf.Point(RIGHT_MARGIN, line_y),
            color=COLOR_BLACK, width=1.0
        )

        # Top line above headers on continuation pages
        if not is_first_page:
            page.draw_line(
                pymupdf.Point(LEFT_MARGIN, LINE_CONT_TABLE_TOP_Y),
                pymupdf.Point(RIGHT_MARGIN, LINE_CONT_TABLE_TOP_Y),
                color=COLOR_BLACK, width=LINE_CONT_TABLE_TOP_WIDTH
            )

    def _draw_opening_balance_row(self, page: pymupdf.Page, data: StatementData):
        """Draw opening balance row on Page 1."""
        sym = data.currency_symbol
        row_y = P1_OPENING_BALANCE_Y

        # Date from period start (e.g. "01 Jul 2026")
        start_date = data.period.split("-")[0].strip()
        # Convert e.g. "01 July 2026" to "01 Jul 2026"
        parts = start_date.split()
        if len(parts) == 3:
            day, month, year = parts
            date_short = f"{day} {month[:3]} {year}"
        else:
            date_short = start_date

        page.insert_text(
            pymupdf.Point(COL_DATE_X, row_y),
            date_short,
            fontname=FONT_NAME_BOLD, fontsize=8.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(COL_DETAILS_X, row_y),
            "Opening balance",
            fontname=FONT_NAME_BOLD, fontsize=8.0, color=COLOR_BLACK
        )

        bal_str = format_currency(data.summary.opening_balance, symbol=sym, is_balance=True)
        bal_x = COL_BALANCE_RIGHT_EDGE - self.font_bold.text_length(bal_str, fontsize=8.0)
        page.insert_text(
            pymupdf.Point(bal_x, row_y),
            bal_str,
            fontname=FONT_NAME_BOLD, fontsize=8.0, color=COLOR_BLACK
        )

    def _draw_closing_balance_row(self, page: pymupdf.Page, data: StatementData, row_y: float):
        """Draw closing balance row on last transaction page."""
        sym = data.currency_symbol

        # Date from period end (e.g. "31 Jul 2026")
        end_date = data.period.split("-")[-1].strip()
        parts = end_date.split()
        if len(parts) == 3:
            day, month, year = parts
            date_short = f"{day} {month[:3]} {year}"
        else:
            date_short = end_date

        page.insert_text(
            pymupdf.Point(COL_DATE_X, row_y),
            date_short,
            fontname=FONT_NAME_BOLD, fontsize=8.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(COL_DETAILS_X, row_y),
            "Closing balance",
            fontname=FONT_NAME_BOLD, fontsize=8.0, color=COLOR_BLACK
        )

        bal_str = format_currency(data.summary.closing_balance, symbol=sym, is_balance=True)
        bal_x = COL_BALANCE_RIGHT_EDGE - self.font_bold.text_length(bal_str, fontsize=8.0)
        page.insert_text(
            pymupdf.Point(bal_x, row_y),
            bal_str,
            fontname=FONT_NAME_BOLD, fontsize=8.0, color=COLOR_BLACK
        )

    def _draw_transaction_row(self, page: pymupdf.Page, tx: Transaction, row_y: float, sym: str):
        """Draw a single transaction row with pixel-exact baseline alignment."""
        # 1. Date (8.0pt Regular)
        page.insert_text(
            pymupdf.Point(COL_DATE_X, row_y),
            tx.date,
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
        )

        # 2. Description (7.0pt Regular, baseline offset -2.05)
        page.insert_text(
            pymupdf.Point(COL_DETAILS_X, row_y + TX_DESCRIPTION_OFFSET_Y),
            tx.description,
            fontname=FONT_NAME_REGULAR, fontsize=7.0, color=COLOR_BLACK
        )

        # 3. Subtype / Transaction Type / FX rate (7.0pt Regular, baseline offset +6.10, gray)
        if tx.type:
            page.insert_text(
                pymupdf.Point(COL_DETAILS_X, row_y + TX_SUBTYPE_OFFSET_Y),
                tx.type,
                fontname=FONT_NAME_REGULAR, fontsize=7.0, color=COLOR_SUBTYPE_GRAY
            )

        # 4. Amount (8.0pt, right-aligned to COL_AMOUNT_RIGHT_EDGE = 483.67)
        # If positive (+): NotoSans-Bold
        # If negative (-): NotoSans-Regular
        amt_str = format_currency(tx.amount, symbol=sym, include_sign=True)
        if tx.amount > 0:
            amt_x = COL_AMOUNT_RIGHT_EDGE - self.font_bold.text_length(amt_str, fontsize=8.0)
            page.insert_text(
                pymupdf.Point(amt_x, row_y),
                amt_str,
                fontname=FONT_NAME_BOLD, fontsize=8.0, color=COLOR_BLACK
            )
        else:
            amt_x = COL_AMOUNT_RIGHT_EDGE - self.font_reg.text_length(amt_str, fontsize=8.0)
            page.insert_text(
                pymupdf.Point(amt_x, row_y),
                amt_str,
                fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
            )

        # 5. Balance (8.0pt Regular, right-aligned to COL_BALANCE_RIGHT_EDGE = 555.00, color #030303)
        if tx.balance is not None:
            bal_str = format_currency(tx.balance, symbol=sym, is_balance=True)
            bal_x = COL_BALANCE_RIGHT_EDGE - self.font_reg.text_length(bal_str, fontsize=8.0)
            page.insert_text(
                pymupdf.Point(bal_x, row_y),
                bal_str,
                fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BALANCE
            )

    def _draw_legal_section(self, page: pymupdf.Page, data: StatementData):
        """Draw official Chase legal terms, interest rate, and FSCS information."""
        sym = data.currency_symbol

        # Section Header
        page.insert_text(
            pymupdf.Point(LEFT_MARGIN, LEGAL_HEADER_Y),
            "Some useful information",
            fontname=FONT_NAME_BOLD, fontsize=9.0, color=COLOR_BLACK
        )
        page.draw_line(
            pymupdf.Point(LEFT_MARGIN, LEGAL_HEADER_LINE_Y),
            pymupdf.Point(RIGHT_MARGIN, LEGAL_HEADER_LINE_Y),
            color=COLOR_BLACK, width=LEGAL_HEADER_LINE_WIDTH
        )

        # Paragraph 1
        page.insert_text(
            pymupdf.Point(LEFT_MARGIN, LEGAL_PARA_1_L1_Y),
            "Some transactions may take a few days to finalise. This means that they may appear on your statement at a later date than when",
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(LEFT_MARGIN, LEGAL_PARA_1_L2_Y),
            "you made them.",
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
        )

        # Foreign currency transactions (9pt Bold)
        page.insert_text(
            pymupdf.Point(LEFT_MARGIN, LEGAL_SUBTITLE_FX_Y),
            "Foreign currency transactions",
            fontname=FONT_NAME_BOLD, fontsize=9.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(LEFT_MARGIN, LEGAL_PARA_FX_Y),
            "When you make foreign currency transactions, we’ll show you the conversion rate we used at the time the transaction was finalised.",
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
        )

        # Interest (9pt Bold)
        page.insert_text(
            pymupdf.Point(LEFT_MARGIN, LEGAL_SUBTITLE_INTEREST_Y),
            "Interest",
            fontname=FONT_NAME_BOLD, fontsize=9.0, color=COLOR_BLACK
        )
        interest_text_1 = (
            f"The AER is {data.interest_rate_aer}. AER is the rate of interest you earn from us on any balance above {sym}0. "
            f"It's short for Annual Equivalent Rate and shows"
        )
        page.insert_text(
            pymupdf.Point(LEFT_MARGIN, LEGAL_PARA_INTEREST_L1_Y),
            interest_text_1,
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(LEFT_MARGIN, LEGAL_PARA_INTEREST_L2_Y),
            "how much interest you’ll earn on your balance each year, including any prior interest payments.",
            fontname=FONT_NAME_REGULAR, fontsize=8.0, color=COLOR_BLACK
        )

        # Divider line
        page.draw_line(
            pymupdf.Point(LEFT_MARGIN, LEGAL_DIVIDER_LINE_Y),
            pymupdf.Point(RIGHT_MARGIN, LEGAL_DIVIDER_LINE_Y),
            color=COLOR_BLACK, width=LEGAL_DIVIDER_LINE_WIDTH
        )

        # FSCS
        page.insert_text(
            pymupdf.Point(LEFT_MARGIN, LEGAL_FSCS_TITLE_Y),
            "Your deposit is eligible for protection by the Financial Services Compensation Scheme (FSCS).",
            fontname=FONT_NAME_REGULAR, fontsize=7.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(LEFT_MARGIN, LEGAL_FSCS_L1_Y),
            "The information sheet and exclusions list are available to view in the app. For further information about the compensation provided by the FSCS, refer",
            fontname=FONT_NAME_REGULAR, fontsize=7.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(LEFT_MARGIN, LEGAL_FSCS_L2_Y),
            "to the FSCS website at ",
            fontname=FONT_NAME_REGULAR, fontsize=7.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(LEGAL_FSCS_LINK_X, LEGAL_FSCS_L2_Y),
            "https://www.fscs.org.uk/",
            fontname=FONT_NAME_REGULAR, fontsize=7.0, color=COLOR_CHASE_BLUE
        )
        page.draw_line(
            pymupdf.Point(LEGAL_FSCS_LINK_X, LEGAL_FSCS_LINK_UNDERLINE_Y),
            pymupdf.Point(LEGAL_FSCS_LINK_UNDERLINE_X1, LEGAL_FSCS_LINK_UNDERLINE_Y),
            color=COLOR_LINK_UNDERLINE, width=LEGAL_FSCS_LINK_UNDERLINE_WIDTH
        )

        # Regulatory details
        page.insert_text(
            pymupdf.Point(LEFT_MARGIN, LEGAL_REG_L1_Y),
            "Chase is a registered trademark and trading name of J.P. Morgan Europe Limited. J.P. Morgan Europe Limited is authorised by the Prudential",
            fontname=FONT_NAME_REGULAR, fontsize=7.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(LEFT_MARGIN, LEGAL_REG_L2_Y),
            "Regulation Authority and regulated by the Financial Conduct Authority and the Prudential Regulation Authority. Our Financial Services Register",
            fontname=FONT_NAME_REGULAR, fontsize=7.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(LEFT_MARGIN, LEGAL_REG_L3_Y),
            "number is 124579. Registered in England & Wales with company number 938937. Our registered office is 25 Bank Street, Canary Wharf, London, E14",
            fontname=FONT_NAME_REGULAR, fontsize=7.0, color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(LEFT_MARGIN, LEGAL_REG_L4_Y),
            "5JP, United Kingdom.",
            fontname=FONT_NAME_REGULAR, fontsize=7.0, color=COLOR_BLACK
        )

    def _draw_footer(self, page: pymupdf.Page, page_num: int, total_pages: int, has_legal: bool):
        """Draw right-aligned 'Page X of Y' footer."""
        footer_text = f"Page {page_num} of {total_pages}"
        footer_y = FOOTER_PAGE_NUM_Y_LAST if has_legal else FOOTER_PAGE_NUM_Y_DEFAULT
        draw_x = FOOTER_PAGE_NUM_RIGHT_EDGE - self.font_reg.text_length(footer_text, fontsize=6.0)
        page.insert_text(
            pymupdf.Point(draw_x, footer_y),
            footer_text,
            fontname=FONT_NAME_REGULAR, fontsize=6.0, color=COLOR_BLACK
        )

    def generate(self, data: StatementData, output_pdf_path: str):
        """
        Generate complete, pixel-perfect Chase bank statement PDF.
        """
        # Ensure financial consistency
        data = process_financials(data)
        page_layouts = paginate_statement(data)
        total_pages = len(page_layouts)

        doc = pymupdf.open()

        for layout in page_layouts:
            page = self._setup_page(doc)
            self._draw_logo(page)

            if layout.is_first_page:
                self._draw_support_box(page)
                self._draw_customer_address(page, data)
                self._draw_account_header(page, data, is_first_page=True)
                self._draw_summary_box(page, data)
                self._draw_table_headers(page, is_first_page=True)

                if layout.has_opening_balance:
                    self._draw_opening_balance_row(page, data)

                # Draw transactions
                curr_y = P1_FIRST_TRANSACTION_Y
                for tx in layout.transactions:
                    self._draw_transaction_row(page, tx, curr_y, data.currency_symbol)
                    curr_y += ROW_HEIGHT_STEP

                if layout.has_closing_balance:
                    self._draw_closing_balance_row(page, data, curr_y)

            elif layout.is_terms_page:
                # Standalone terms page: retains header and legal section
                self._draw_account_header(page, data, is_first_page=False)
                self._draw_table_headers(page, is_first_page=False)
                self._draw_legal_section(page, data)

            else:
                # Standard continuation page
                self._draw_account_header(page, data, is_first_page=False)
                self._draw_table_headers(page, is_first_page=False)

                curr_y = CONT_FIRST_TRANSACTION_Y
                for tx in layout.transactions:
                    self._draw_transaction_row(page, tx, curr_y, data.currency_symbol)
                    curr_y += ROW_HEIGHT_STEP

                if layout.has_closing_balance:
                    self._draw_closing_balance_row(page, data, curr_y)

                if layout.has_legal_section:
                    self._draw_legal_section(page, data)

            # Footer
            self._draw_footer(page, layout.page_number, total_pages, layout.has_legal_section)

        # Set official Chase PDF metadata
        doc.set_metadata({
            "format": "PDF 1.3",
            "title": "Chase statement",
            "author": "",
            "subject": "",
            "keywords": "",
            "creator": "J.P. Morgan Chase",
            "producer": "iOS Version 26.5.2 (Build 23F84) Quartz PDFContext"
        })

        os.makedirs(os.path.dirname(os.path.abspath(output_pdf_path)), exist_ok=True)
        doc.save(output_pdf_path)
        doc.close()
