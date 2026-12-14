"""
engine/pdf_builder.py - Pixel-Perfect PyMuPDF rendering engine for Revolut statements.
"""

import os
import pymupdf
from typing import List, Optional, Tuple
from decimal import Decimal
from constants import (
    PAGE_WIDTH,
    PAGE_HEIGHT,
    LEFT_MARGIN,
    RIGHT_MARGIN,
    COLOR_TEXT,
    COLOR_LINE,
    FONT_SIZE_TITLE,
    FONT_SIZE_SECTION_HEADER,
    FONT_SIZE_CUSTOMER_NAME,
    FONT_SIZE_BODY,
    FONT_SIZE_PHONE_QR,
    FONT_SIZE_LEGAL_FOOTER,
    FONT_SIZE_SUBLINE,
    FONT_REGULAR_PATH,
    FONT_MEDIUM_PATH,
    FONT_BOLD_PATH,
    LOGO_PATH,
    QR_CODE_PATH,
    LOGO_BBOX,
    HEADER_TITLE_Y,
    HEADER_GEN_DATE_Y,
    HEADER_ENTITY_Y,
    CUSTOMER_NAME_Y,
    CUSTOMER_ADDR_START_Y,
    CUSTOMER_ADDR_LINE_STEP,
    METADATA_LABEL_X,
    METADATA_VALUE_X,
    METADATA_IBAN_Y,
    METADATA_BIC_Y,
    METADATA_SORT_CODE_Y,
    METADATA_ACCOUNT_NO_Y,
    SUMMARY_TITLE_Y,
    SUMMARY_HEADER_TOP_LINE_Y,
    SUMMARY_HEADER_BOT_LINE_Y,
    SUMMARY_HEADER_TEXT_Y,
    SUMMARY_CLOSING_L1_Y,
    SUMMARY_CLOSING_L2_Y,
    SUMMARY_COL_PRODUCT_X,
    SUMMARY_COL_OPENING_X,
    SUMMARY_COL_MONEY_OUT_X,
    SUMMARY_COL_MONEY_IN_X,
    SUMMARY_COL_CLOSING_RIGHT_X,
    SUMMARY_ROW1_MAIN_Y,
    SUMMARY_ROW1_SUB_Y,
    SUMMARY_ROW1_BOT_Y,
    SUMMARY_ROW2_MAIN_Y,
    SUMMARY_NOTE_Y,
    PENDING_TITLE_Y,
    PENDING_HEADER_LINE_Y,
    PENDING_HEADER_TEXT_Y,
    PENDING_COL_DATE_X,
    PENDING_COL_DESC_X,
    PENDING_COL_OUT_X,
    PENDING_COL_IN_X,
    P1_TRANSACTIONS_TITLE_Y,
    P1_TRANSACTIONS_HEADER_TEXT_Y,
    P1_TRANSACTIONS_HEADER_LINE_Y,
    P2_TRANSACTIONS_HEADER_TEXT_Y,
    P2_TRANSACTIONS_HEADER_LINE_Y,
    TABLE_COL_DATE_X,
    TABLE_COL_DESC_X,
    TABLE_COL_OUT_X,
    TABLE_COL_IN_X,
    TABLE_COL_BALANCE_RIGHT_X,
    TABLE_LINE_X0,
    TABLE_LINE_X1,
    LINE_WIDTH_HEADER,
    LINE_WIDTH_ROW,
    ROW_MAIN_TEXT_DY,
    ROW_SUBLINE_1_DY,
    ROW_SUBLINE_STEP_DY,
    REVERTED_HEADER_DY,
    REVERTED_LINE_DY,
    FOOTER_QR_BBOX,
    FOOTER_HELP_X,
    FOOTER_HELP_L1_Y,
    FOOTER_HELP_L2_Y,
    FOOTER_HELP_L3_Y,
    FOOTER_HELP_L4_Y,
    FOOTER_LEGAL_X,
    FOOTER_LEGAL_START_Y,
    FOOTER_LEGAL_STEP_Y,
    FOOTER_COPYRIGHT_X,
    FOOTER_COPYRIGHT_Y,
    FOOTER_PAGE_NUM_RIGHT_X,
    FOOTER_PAGE_NUM_Y,
    CURRENCIES
)
from engine.models import StatementData, Transaction, PendingItem, RevertedItem
from engine.financial import format_amount
from engine.layout import plan_statement_pages, PagePlan

class RevolutPDFBuilder:
    def __init__(self, stmt: StatementData):
        self.stmt = stmt
        self.doc = pymupdf.open()
        self.currency_info = CURRENCIES.get(stmt.currency, CURRENCIES["GBP"])
        self.font_regular = pymupdf.Font(fontfile=FONT_REGULAR_PATH)
        self.font_bold = pymupdf.Font(fontfile=FONT_BOLD_PATH)
        
    def _measure_text(self, text: str, fontsize: float, is_bold: bool = False) -> float:
        font = self.font_bold if is_bold else self.font_regular
        return font.text_length(text, fontsize)
        
    def _draw_horizontal_line(self, page: pymupdf.Page, y: float, thickness: float = LINE_WIDTH_ROW, x0: float = TABLE_LINE_X0, x1: float = TABLE_LINE_X1):
        """Draw filled rectangle line matching exact PDF rendering."""
        rect = pymupdf.Rect(x0, y, x1, y + thickness)
        page.draw_rect(rect, color=None, fill=COLOR_LINE)
        
    def _insert_text(self, page: pymupdf.Page, x: float, y: float, text: str, fontsize: float, is_bold: bool = False, color=COLOR_TEXT):
        """Insert text at baseline coordinates with bold or regular font."""
        if not text:
            return
        fontname = "Roboto-Bold" if is_bold else "Roboto-Regular"
        page.insert_text(
            (x, y),
            text,
            fontname=fontname,
            fontsize=fontsize,
            color=color
        )
        
    def _insert_text_right_aligned(self, page: pymupdf.Page, right_x: float, y: float, text: str, fontsize: float, is_bold: bool = False, color=COLOR_TEXT):
        """Insert text right-aligned to right_x baseline."""
        if not text:
            return
        width = self._measure_text(text, fontsize, is_bold=is_bold)
        self._insert_text(page, right_x - width, y, text, fontsize, is_bold=is_bold, color=color)
        
    def _register_fonts_and_images(self, page: pymupdf.Page):
        page.insert_font(fontname="Roboto-Regular", fontfile=FONT_REGULAR_PATH)
        page.insert_font(fontname="Roboto-Bold", fontfile=FONT_BOLD_PATH)
        
    def _render_header(self, page: pymupdf.Page):
        # Revolut Logo
        if os.path.exists(LOGO_PATH):
            page.insert_image(pymupdf.Rect(LOGO_BBOX), filename=LOGO_PATH)
            
        # Top-Right Header Texts
        title_text = f"{self.stmt.currency} Statement"
        self._insert_text_right_aligned(page, RIGHT_MARGIN, HEADER_TITLE_Y, title_text, FONT_SIZE_TITLE, is_bold=True)
        
        gen_text = f"Generated on the {self.stmt.generated_date}"
        self._insert_text_right_aligned(page, RIGHT_MARGIN, HEADER_GEN_DATE_Y, gen_text, FONT_SIZE_BODY, is_bold=False)
        
        entity_text = self.stmt.entity_name or self.currency_info.get("entity_name", "Revolut Ltd")
        self._insert_text_right_aligned(page, RIGHT_MARGIN, HEADER_ENTITY_Y, entity_text, FONT_SIZE_BODY, is_bold=False)
        
    def _render_customer_details(self, page: pymupdf.Page):
        cust = self.stmt.customer
        
        # Name (Bold 12.38 pt)
        self._insert_text(page, LEFT_MARGIN, CUSTOMER_NAME_Y, cust.name, FONT_SIZE_CUSTOMER_NAME, is_bold=True)
        
        # Address Lines (Bold 8.25 pt)
        cur_y = CUSTOMER_ADDR_START_Y
        for line in cust.address_lines:
            self._insert_text(page, LEFT_MARGIN, cur_y, line, FONT_SIZE_BODY, is_bold=True)
            cur_y += CUSTOMER_ADDR_LINE_STEP
            
        # Account Metadata Box (Labels are Bold, Values are Regular)
        is_uk = self.currency_info.get("sort_code", True)
        if is_uk:
            if cust.iban:
                self._insert_text(page, METADATA_LABEL_X, METADATA_IBAN_Y, "IBAN", FONT_SIZE_BODY, is_bold=True)
                self._insert_text(page, METADATA_VALUE_X, METADATA_IBAN_Y, cust.iban, FONT_SIZE_BODY, is_bold=False)
            if cust.bic:
                self._insert_text(page, METADATA_LABEL_X, METADATA_BIC_Y, "BIC", FONT_SIZE_BODY, is_bold=True)
                self._insert_text(page, METADATA_VALUE_X, METADATA_BIC_Y, cust.bic, FONT_SIZE_BODY, is_bold=False)
            if cust.sort_code:
                self._insert_text(page, METADATA_LABEL_X, METADATA_SORT_CODE_Y, "Sort Code", FONT_SIZE_BODY, is_bold=True)
                self._insert_text(page, METADATA_VALUE_X, METADATA_SORT_CODE_Y, cust.sort_code, FONT_SIZE_BODY, is_bold=False)
            if cust.account_number:
                self._insert_text(page, METADATA_LABEL_X, METADATA_ACCOUNT_NO_Y, "Account Number", FONT_SIZE_BODY, is_bold=True)
                self._insert_text(page, METADATA_VALUE_X, METADATA_ACCOUNT_NO_Y, cust.account_number, FONT_SIZE_BODY, is_bold=False)
        else:
            # EU / International formatting
            val_x = 376.13
            if cust.iban:
                self._insert_text(page, METADATA_LABEL_X, METADATA_IBAN_Y, "IBAN", FONT_SIZE_BODY, is_bold=True)
                self._insert_text(page, val_x, METADATA_IBAN_Y, cust.iban, FONT_SIZE_BODY, is_bold=False)
            if cust.bic:
                self._insert_text(page, METADATA_LABEL_X, METADATA_BIC_Y, "BIC", FONT_SIZE_BODY, is_bold=True)
                self._insert_text(page, val_x, METADATA_BIC_Y, cust.bic, FONT_SIZE_BODY, is_bold=False)
                
    def _render_summary_table(self, page: pymupdf.Page):
        summary = self.stmt.summary
        if not summary:
            return
            
        # Title (Balance summary - non-bold as specified)
        self._insert_text(page, LEFT_MARGIN, SUMMARY_TITLE_Y, "Balance summary", FONT_SIZE_SECTION_HEADER, is_bold=False)
        
        # Header Lines
        self._draw_horizontal_line(page, SUMMARY_HEADER_TOP_LINE_Y, LINE_WIDTH_HEADER)
        self._draw_horizontal_line(page, SUMMARY_HEADER_BOT_LINE_Y, LINE_WIDTH_HEADER)
        
        # Header Columns (Bold)
        self._insert_text(page, SUMMARY_COL_PRODUCT_X, SUMMARY_HEADER_TEXT_Y, "Product", FONT_SIZE_BODY, is_bold=True)
        self._insert_text(page, SUMMARY_COL_OPENING_X, SUMMARY_HEADER_TEXT_Y, "Opening balance", FONT_SIZE_BODY, is_bold=True)
        self._insert_text(page, SUMMARY_COL_MONEY_OUT_X, SUMMARY_HEADER_TEXT_Y, "Money out", FONT_SIZE_BODY, is_bold=True)
        self._insert_text(page, SUMMARY_COL_MONEY_IN_X, SUMMARY_HEADER_TEXT_Y, "Money in", FONT_SIZE_BODY, is_bold=True)
        self._insert_text_right_aligned(page, SUMMARY_COL_CLOSING_RIGHT_X, SUMMARY_CLOSING_L1_Y, "Closing ", FONT_SIZE_BODY, is_bold=True)
        self._insert_text_right_aligned(page, SUMMARY_COL_CLOSING_RIGHT_X, SUMMARY_CLOSING_L2_Y, "balance", FONT_SIZE_BODY, is_bold=True)
        
        # Row 1: Account (E-Money)
        self._insert_text(page, SUMMARY_COL_PRODUCT_X, SUMMARY_ROW1_MAIN_Y, summary.product_name, FONT_SIZE_BODY, is_bold=False)
        self._insert_text(page, SUMMARY_COL_PRODUCT_X, SUMMARY_ROW1_SUB_Y, summary.product_subline, FONT_SIZE_SUBLINE, is_bold=False)
        
        open_str = format_amount(summary.opening_balance, self.stmt.currency)
        out_str = format_amount(summary.total_money_out, self.stmt.currency)
        in_str = format_amount(summary.total_money_in, self.stmt.currency)
        close_str = format_amount(summary.closing_balance, self.stmt.currency, is_balance=True)
        
        self._insert_text(page, SUMMARY_COL_OPENING_X, SUMMARY_ROW1_MAIN_Y, open_str, FONT_SIZE_BODY, is_bold=False)
        self._insert_text(page, SUMMARY_COL_MONEY_OUT_X, SUMMARY_ROW1_MAIN_Y, out_str, FONT_SIZE_BODY, is_bold=False)
        self._insert_text(page, SUMMARY_COL_MONEY_IN_X, SUMMARY_ROW1_MAIN_Y, in_str, FONT_SIZE_BODY, is_bold=False)
        self._insert_text_right_aligned(page, SUMMARY_COL_CLOSING_RIGHT_X, SUMMARY_ROW1_MAIN_Y, close_str, FONT_SIZE_BODY, is_bold=False)
        
        self._draw_horizontal_line(page, SUMMARY_ROW1_BOT_Y, LINE_WIDTH_ROW)
        
        # Row 2: Total
        self._insert_text(page, SUMMARY_COL_PRODUCT_X, SUMMARY_ROW2_MAIN_Y, "Total", FONT_SIZE_BODY, is_bold=False)
        self._insert_text(page, SUMMARY_COL_OPENING_X, SUMMARY_ROW2_MAIN_Y, open_str, FONT_SIZE_BODY, is_bold=False)
        self._insert_text(page, SUMMARY_COL_MONEY_OUT_X, SUMMARY_ROW2_MAIN_Y, out_str, FONT_SIZE_BODY, is_bold=False)
        self._insert_text(page, SUMMARY_COL_MONEY_IN_X, SUMMARY_ROW2_MAIN_Y, in_str, FONT_SIZE_BODY, is_bold=False)
        self._insert_text_right_aligned(page, SUMMARY_COL_CLOSING_RIGHT_X, SUMMARY_ROW2_MAIN_Y, close_str, FONT_SIZE_BODY, is_bold=False)
        
        # Note
        note_text = ("The balance on your statement might differ from the balance shown in your app. "
                     "The statement balance only reflects completed transactions, while the app shows "
                     "the balance available for use, which accounts for pending transactions.")
        self._insert_text(page, LEFT_MARGIN, SUMMARY_NOTE_Y, note_text, FONT_SIZE_SUBLINE, is_bold=False)

    def _render_pending_section(self, page: pymupdf.Page, pending_items: List[PendingItem]):
        title = f"Pending from {self.stmt.start_date} to {self.stmt.end_date}"
        self._insert_text(page, LEFT_MARGIN, PENDING_TITLE_Y, title, FONT_SIZE_SECTION_HEADER, is_bold=False)
        
        # Header Columns & Line (Bold headers)
        self._insert_text(page, PENDING_COL_DATE_X, PENDING_HEADER_TEXT_Y, "Start date", FONT_SIZE_BODY, is_bold=True)
        self._insert_text(page, PENDING_COL_DESC_X, PENDING_HEADER_TEXT_Y, "Description", FONT_SIZE_BODY, is_bold=True)
        self._insert_text(page, PENDING_COL_OUT_X, PENDING_HEADER_TEXT_Y, "Money out", FONT_SIZE_BODY, is_bold=True)
        self._insert_text(page, PENDING_COL_IN_X, PENDING_HEADER_TEXT_Y, "Money in", FONT_SIZE_BODY, is_bold=True)
        self._draw_horizontal_line(page, PENDING_HEADER_LINE_Y, LINE_WIDTH_HEADER)
        
        # Render rows
        cur_y = PENDING_HEADER_LINE_Y
        for item in pending_items:
            # Main line
            main_baseline = cur_y + ROW_MAIN_TEXT_DY
            self._insert_text(page, PENDING_COL_DATE_X, main_baseline, item.start_date, FONT_SIZE_BODY, is_bold=False)
            self._insert_text(page, PENDING_COL_DESC_X, main_baseline, item.description, FONT_SIZE_BODY, is_bold=False)
            if item.money_out is not None:
                self._insert_text(page, PENDING_COL_OUT_X, main_baseline, format_amount(item.money_out, self.stmt.currency), FONT_SIZE_BODY, is_bold=False)
            if item.money_in is not None:
                self._insert_text(page, PENDING_COL_IN_X, main_baseline, format_amount(item.money_in, self.stmt.currency), FONT_SIZE_BODY, is_bold=False)
                
            # Sublines
            for s_idx, sub in enumerate(item.sublines):
                sub_baseline = cur_y + ROW_SUBLINE_1_DY + s_idx * ROW_SUBLINE_STEP_DY
                self._insert_text(page, PENDING_COL_DESC_X, sub_baseline, sub.text, FONT_SIZE_SUBLINE, is_bold=False)
                if sub.secondary_text:
                    if sub.secondary_col == "money_in":
                        self._insert_text(page, PENDING_COL_IN_X, sub_baseline, sub.secondary_text, FONT_SIZE_SUBLINE, is_bold=False)
                    else:
                        self._insert_text(page, PENDING_COL_OUT_X, sub_baseline, sub.secondary_text, FONT_SIZE_SUBLINE, is_bold=False)
                        
            from engine.layout import calculate_row_height
            h = calculate_row_height(len(item.sublines))
            cur_y += h
            self._draw_horizontal_line(page, cur_y, LINE_WIDTH_ROW)

    def _render_transactions_header(self, page: pymupdf.Page, is_p1: bool):
        if is_p1:
            title = f"Account transactions from {self.stmt.start_date} to {self.stmt.end_date}"
            self._insert_text(page, LEFT_MARGIN, P1_TRANSACTIONS_TITLE_Y, title, FONT_SIZE_SECTION_HEADER, is_bold=False)
            header_text_y = P1_TRANSACTIONS_HEADER_TEXT_Y
            header_line_y = P1_TRANSACTIONS_HEADER_LINE_Y
        else:
            header_text_y = P2_TRANSACTIONS_HEADER_TEXT_Y
            header_line_y = P2_TRANSACTIONS_HEADER_LINE_Y
            
        self._insert_text(page, TABLE_COL_DATE_X, header_text_y, "Date", FONT_SIZE_BODY, is_bold=True)
        self._insert_text(page, TABLE_COL_DESC_X, header_text_y, "Description", FONT_SIZE_BODY, is_bold=True)
        self._insert_text(page, TABLE_COL_OUT_X, header_text_y, "Money out", FONT_SIZE_BODY, is_bold=True)
        self._insert_text(page, TABLE_COL_IN_X, header_text_y, "Money in", FONT_SIZE_BODY, is_bold=True)
        self._insert_text_right_aligned(page, TABLE_COL_BALANCE_RIGHT_X, header_text_y, "Balance", FONT_SIZE_BODY, is_bold=True)
        
        self._draw_horizontal_line(page, header_line_y, LINE_WIDTH_HEADER)

    def _render_transaction_row(self, page: pymupdf.Page, tx: Transaction, y_top: float, row_height: float):
        main_baseline = y_top + ROW_MAIN_TEXT_DY
        
        # Main Line
        self._insert_text(page, TABLE_COL_DATE_X, main_baseline, tx.date, FONT_SIZE_BODY)
        self._insert_text(page, TABLE_COL_DESC_X, main_baseline, tx.description, FONT_SIZE_BODY)
        
        if tx.money_out is not None:
            self._insert_text(page, TABLE_COL_OUT_X, main_baseline, format_amount(tx.money_out, self.stmt.currency), FONT_SIZE_BODY)
        if tx.money_in is not None:
            self._insert_text(page, TABLE_COL_IN_X, main_baseline, format_amount(tx.money_in, self.stmt.currency), FONT_SIZE_BODY)
            
        if tx.balance is not None:
            bal_str = format_amount(tx.balance, self.stmt.currency, is_balance=True)
            self._insert_text_right_aligned(page, TABLE_COL_BALANCE_RIGHT_X, main_baseline, bal_str, FONT_SIZE_BODY)
            
        # Sublines
        for s_idx, sub in enumerate(tx.sublines):
            sub_baseline = y_top + ROW_SUBLINE_1_DY + s_idx * ROW_SUBLINE_STEP_DY
            self._insert_text(page, TABLE_COL_DESC_X, sub_baseline, sub.text, FONT_SIZE_SUBLINE)
            if sub.secondary_text:
                if sub.secondary_col == "money_in":
                    self._insert_text(page, TABLE_COL_IN_X, sub_baseline, sub.secondary_text, FONT_SIZE_SUBLINE)
                else:
                    self._insert_text(page, TABLE_COL_OUT_X, sub_baseline, sub.secondary_text, FONT_SIZE_SUBLINE)
                    
        # Separator Line below row
        self._draw_horizontal_line(page, y_top + row_height, LINE_WIDTH_ROW)

    def _render_reverted_section(self, page: pymupdf.Page, title_y: float, items: List[Tuple[RevertedItem, float, float]]):
        title = f"Reverted from {self.stmt.start_date} to {self.stmt.end_date}"
        self._insert_text(page, LEFT_MARGIN, title_y, title, FONT_SIZE_SECTION_HEADER)
        
        header_text_y = title_y + REVERTED_HEADER_DY
        header_line_y = title_y + REVERTED_LINE_DY
        
        self._insert_text(page, PENDING_COL_DATE_X, header_text_y, "Start date", FONT_SIZE_BODY)
        self._insert_text(page, PENDING_COL_DESC_X, header_text_y, "Description", FONT_SIZE_BODY)
        self._insert_text(page, PENDING_COL_OUT_X, header_text_y, "Money out", FONT_SIZE_BODY)
        self._insert_text(page, PENDING_COL_IN_X, header_text_y, "Money in", FONT_SIZE_BODY)
        self._draw_horizontal_line(page, header_line_y, LINE_WIDTH_HEADER)
        
        for item, y_top, row_height in items:
            main_baseline = y_top + ROW_MAIN_TEXT_DY
            self._insert_text(page, PENDING_COL_DATE_X, main_baseline, item.start_date, FONT_SIZE_BODY)
            self._insert_text(page, PENDING_COL_DESC_X, main_baseline, item.description, FONT_SIZE_BODY)
            if item.money_out is not None:
                self._insert_text(page, PENDING_COL_OUT_X, main_baseline, format_amount(item.money_out, self.stmt.currency), FONT_SIZE_BODY)
            if item.money_in is not None:
                self._insert_text(page, PENDING_COL_IN_X, main_baseline, format_amount(item.money_in, self.stmt.currency), FONT_SIZE_BODY)
                
            for s_idx, sub in enumerate(item.sublines):
                sub_baseline = y_top + ROW_SUBLINE_1_DY + s_idx * ROW_SUBLINE_STEP_DY
                self._insert_text(page, PENDING_COL_DESC_X, sub_baseline, sub.text, FONT_SIZE_SUBLINE)
                if sub.secondary_text:
                    if sub.secondary_col == "money_in":
                        self._insert_text(page, PENDING_COL_IN_X, sub_baseline, sub.secondary_text, FONT_SIZE_SUBLINE)
                    else:
                        self._insert_text(page, PENDING_COL_OUT_X, sub_baseline, sub.secondary_text, FONT_SIZE_SUBLINE)
                        
            self._draw_horizontal_line(page, y_top + row_height, LINE_WIDTH_ROW)

    def _render_footer(self, page: pymupdf.Page, page_num: int, total_pages: int):
        # QR Code
        if os.path.exists(QR_CODE_PATH):
            page.insert_image(pymupdf.Rect(FOOTER_QR_BBOX), filename=QR_CODE_PATH)
            
        # Help Block
        self._insert_text(page, FOOTER_HELP_X, FOOTER_HELP_L1_Y, "Report lost or stolen card", FONT_SIZE_BODY)
        phone = self.currency_info.get("phone", "+44 20 3322 8352")
        self._insert_text(page, FOOTER_HELP_X, FOOTER_HELP_L2_Y, phone, FONT_SIZE_PHONE_QR)
        self._insert_text(page, FOOTER_HELP_X, FOOTER_HELP_L3_Y, "Get help directly in app", FONT_SIZE_BODY)
        self._insert_text(page, FOOTER_HELP_X, FOOTER_HELP_L4_Y, "Scan the QR code", FONT_SIZE_PHONE_QR)
        
        # Legal Regulatory Disclaimer Block
        is_uk = self.currency_info.get("fca_disclaimer", True)
        if is_uk:
            legal_lines = [
                "Revolut Ltd (No. 08804411) is authorised by the Financial Conduct Authority under the Electronic Money Regulations 2011 (Firm ",
                "Reference 900562). Registered address: 30 South Colonnade, London, United Kingdom, E14 5HX. Insurance related-products are ",
                "provided by Revolut Travel Ltd which is authorised by the Financial Conduct Authority to undertake insurance distribution activities ",
                "(FCA No: 780586) and by Revolut Ltd, an Appointed Representative of Revolut Travel Ltd in relation to insurance distribution ",
                "activities. Trading and investment services are provided by Revolut Trading Ltd (No. 832790). Revolut Trading Ltd is an appointed ",
                "representative of Resolution Compliance Ltd (No. 574048) which is authorised and regulated by the Financial Conduct Authority. ",
                "Revolut Trading Ltd is a wholly owned subsidiary of Revolut Ltd."
            ]
        else:
            legal_lines = [
                "Revolut Bank UAB is a bank licensed in the Republic of Lithuania with company number 304580906 and authorization code LB002119. ",
                "Its registered address is Konstitucijos Ave. 21B, LT-08130 Vilnius, Republic of Lithuania. Revolut Bank UAB is authorized by the European ",
                "Central Bank and regulated by the Bank of Lithuania and the European Central Bank. Deposits are protected by the Lithuanian Deposit ",
                "Guarantee Scheme, but some exceptions may apply. Please see our information document on deposit protection here. For more ",
                "information on the Public Institution Deposit and Investment Insurance (Viešoji įstaiga “Indėlių ir investicijų draudimas”), please visit ",
                "www.iidraudimas.lt. If you have any questions, please contact us via the in-app chat in the Revolut app."
            ]
            
        cur_legal_y = FOOTER_LEGAL_START_Y
        for line in legal_lines:
            self._insert_text(page, FOOTER_LEGAL_X, cur_legal_y, line, FONT_SIZE_LEGAL_FOOTER)
            cur_legal_y += FOOTER_LEGAL_STEP_Y
            
        # Bottom Line
        entity_name = self.stmt.entity_name or self.currency_info.get("entity_name", "Revolut Ltd")
        copyright_text = f"© {self.stmt.copyright_year} {entity_name}"
        self._insert_text(page, FOOTER_COPYRIGHT_X, FOOTER_COPYRIGHT_Y, copyright_text, FONT_SIZE_BODY)
        
        page_num_text = f"Page {page_num} of {total_pages}"
        self._insert_text_right_aligned(page, FOOTER_PAGE_NUM_RIGHT_X, FOOTER_PAGE_NUM_Y, page_num_text, FONT_SIZE_BODY)

    def build(self, output_path: str) -> None:
        """Renders all pages and saves the PDF statement."""
        page_plans = plan_statement_pages(self.stmt)
        total_pages = len(page_plans)
        
        for plan in page_plans:
            page = self.doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
            self._register_fonts_and_images(page)
            
            # Header & Footer (on every page)
            self._render_header(page)
            self._render_footer(page, plan.page_number, total_pages)
            
            # Page 1 Customer details & Summary
            if plan.is_first_page:
                self._render_customer_details(page)
                self._render_summary_table(page)
                if plan.render_pending_section:
                    self._render_pending_section(page, plan.pending_items)
                    
            # Transactions
            if plan.render_transactions_header:
                self._render_transactions_header(page, plan.is_first_page)
                for tx, y_top, row_h in plan.transactions:
                    self._render_transaction_row(page, tx, y_top, row_h)
                    
            # Reverted Items
            if plan.render_reverted_header:
                self._render_reverted_section(page, plan.reverted_title_y, plan.reverted_items)
                
        self.doc.save(output_path)
        self.doc.close()
