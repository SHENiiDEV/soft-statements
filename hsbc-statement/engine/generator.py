"""
HSBC UK Statement PDF Generator (Pixel-Perfect)
Generates the complete PDF using PyMuPDF based on reverse-engineered metrics.
"""

import pymupdf
from typing import Dict, Any, List, Tuple
from decimal import Decimal
import os

import constants
from engine.financial import FinancialEngine, Transaction
from engine.layout import LayoutEngine, PageLayout

class StatementGenerator:
    def __init__(self, assets_dir: str = "templates/assets"):
        self.assets_dir = assets_dir
        self.logo_path = os.path.join(assets_dir, "hsbc_logo.png")
        self.summary_box_path = os.path.join(assets_dir, "summary_box.png")
        self.table_banner_path = os.path.join(assets_dir, "table_header_banner.png")
        self.terms_template_path = "templates/terms_page.pdf"
        self.font_roman = pymupdf.Font("times-roman")
        self.font_bold = pymupdf.Font("times-bold")
        self.font_bolditalic = pymupdf.Font("times-bolditalic")

    def format_money(self, val: Decimal | float | None) -> str:
        if val is None:
            return ""
        d = abs(Decimal(str(val))).quantize(Decimal("0.01"))
        return f"{d:,.2f}"

    def draw_barcode(self, page: pymupdf.Page, bbox: Tuple[float, float, float, float] = constants.P1_BARCODE_BBOX):
        """Draws a crisp Royal Mail 4-state barcode with exact dimensions."""
        # Check if sample barcode image exists
        barcode_sample = os.path.join(self.assets_dir, "barcode_sample1.png")
        if os.path.exists(barcode_sample):
            page.insert_image(pymupdf.Rect(bbox), filename=barcode_sample)
            return

        # Fallback vector barcode drawing
        x0, y0, x1, y1 = bbox
        width = x1 - x0
        height = y1 - y0
        num_bars = 48
        bar_width = 1.10
        gap = (width - num_bars * bar_width) / (num_bars - 1)
        track_y0 = y0 + height * 0.35
        track_y1 = y0 + height * 0.65

        # Bar patterns (0=tracker, 1=ascender, 2=descender, 3=full)
        pattern = [3, 0, 1, 2, 0, 1, 3, 2, 0, 1, 0, 2, 3, 1, 0, 2, 1, 0, 3, 2,
                   0, 1, 2, 0, 3, 1, 2, 0, 1, 3, 0, 2, 1, 0, 3, 2, 0, 1, 2, 3,
                   0, 1, 2, 0, 1, 0, 2, 3]

        for i, bar_type in enumerate(pattern):
            bx = x0 + i * (bar_width + gap)
            by0 = y0 if bar_type in (1, 3) else track_y0
            by1 = y1 if bar_type in (2, 3) else track_y1
            page.draw_line(pymupdf.Point(bx, by0), pymupdf.Point(bx, by1), color=constants.COLOR_BLACK, width=bar_width)

    def draw_common_header(self, page: pymupdf.Page, is_p1: bool, data: Dict[str, Any]):
        """Draws logo and top-right contact information."""
        # Logo
        page.insert_image(pymupdf.Rect(constants.P1_LOGO_BBOX), filename=self.logo_path)

        # Contact Info (top right)
        tel_num = data.get("contact_tel", "03457 404 404")
        if tel_num:
            page.insert_text(constants.P1_CONTACT_TEL_ORIGIN, f"Contact tel {tel_num}", fontname=constants.FONT_REGULAR, fontsize=10.0)
        else:
            page.insert_text(constants.P1_CONTACT_TEL_ORIGIN, "Contact tel", fontname=constants.FONT_REGULAR, fontsize=10.0)

        page.insert_text(constants.P1_CALL_TIMES_ORIGIN, "see reverse for call times", fontname=constants.FONT_REGULAR, fontsize=8.0)
        page.insert_text(constants.P1_TEXT_PHONE_ORIGIN, "Text phone 03457 125 563", fontname=constants.FONT_REGULAR, fontsize=10.0)
        page.insert_text(constants.P1_DEAF_IMPAIRED_ORIGIN, "used by deaf or speech impaired customers", fontname=constants.FONT_REGULAR, fontsize=8.0)
        page.insert_text(constants.P1_WEBSITE_ORIGIN, "www.hsbc.co.uk", fontname=constants.FONT_REGULAR, fontsize=10.0)

        # "Your Statement" (Red)
        page.insert_text(constants.P1_YOUR_STATEMENT_ORIGIN, "Your Statement", fontname=constants.FONT_REGULAR, fontsize=16.0, color=constants.COLOR_RED)

    def draw_page_1(self, page: pymupdf.Page, data: Dict[str, Any], layout: PageLayout, summary_figures: Dict[str, Any]):
        self.draw_common_header(page, is_p1=True, data=data)

        # Recipient Address
        address_lines = data.get("recipient_address", [])
        for i, line in enumerate(address_lines):
            ay = constants.P1_ADDRESS_START_Y + i * constants.P1_ADDRESS_LINE_HEIGHT
            page.insert_text((constants.P1_ADDRESS_X, ay), line, fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_BODY)

        # Barcode
        self.draw_barcode(page, constants.P1_BARCODE_BBOX)

        # Account Summary Box
        page.insert_image(pymupdf.Rect(constants.P1_SUMMARY_BOX_BBOX), filename=self.summary_box_path)
        page.insert_text(constants.P1_SUMMARY_TITLE_ORIGIN, "Account Summary", fontname=constants.FONT_BOLD, fontsize=10.0)

        # Summary Rows
        rows = [
            ("Opening Balance", f"£{self.format_money(summary_figures['opening_balance'])}"),
            ("Payments In", f"£{self.format_money(summary_figures['total_paid_in'])}"),
            ("Payments Out", f"£{self.format_money(summary_figures['total_paid_out'])}"),
            ("Closing Balance", f"£{self.format_money(summary_figures['closing_balance'])}"),
        ]
        if data.get("arranged_overdraft_limit") is not None:
            rows.append(("Arranged Overdraft Limit", f"£{self.format_money(data['arranged_overdraft_limit'])}"))

        row_keys = ["opening_balance", "payments_in", "payments_out", "closing_balance", "overdraft_limit"]
        for idx, (label, val_str) in enumerate(rows):
            ry = constants.P1_SUMMARY_ROWS_Y[row_keys[idx]]
            page.insert_text((constants.P1_SUMMARY_LABEL_X, ry), label, fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_BODY)
            # Right-align value
            val_len = self.font_roman.text_length(val_str, fontsize=constants.SIZE_BODY)
            page.insert_text((constants.P1_SUMMARY_VALUE_RIGHT_X - val_len, ry), val_str, fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_BODY)

        # Middle Metadata
        page.insert_text(constants.P1_PERIOD_ORIGIN, data.get("statement_period", ""), fontname=constants.FONT_BOLD, fontsize=constants.SIZE_HEADER_LARGE)
        
        # IBAN / BIC
        page.insert_text(constants.P1_IBAN_LABEL_ORIGIN, "International Bank Account Number", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)
        page.insert_text(constants.P1_IBAN_VALUE_ORIGIN, data.get("iban", ""), fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_BODY)
        
        page.insert_text(constants.P1_BIC_LABEL_ORIGIN, "Bank Identifier Code", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)
        page.insert_text(constants.P1_BIC_VALUE_ORIGIN, data.get("bic", ""), fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_BODY)

        # Account details headers & values
        page.insert_text((constants.P1_ACC_NAME_X, constants.P1_ACC_LABELS_Y), "Account", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P1_ACC_NAME_WORD2_X, constants.P1_ACC_LABELS_Y), "Name", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P1_SORTCODE_X, constants.P1_ACC_LABELS_Y), "Sortcode", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P1_ACC_NUMBER_X, constants.P1_ACC_LABELS_Y), "Account", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P1_ACC_NUMBER_WORD2_X, constants.P1_ACC_LABELS_Y), "Number", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P1_SHEET_LABEL_X, constants.P1_ACC_LABELS_Y), "Sheet", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P1_SHEET_NUMBER_WORD2_X, constants.P1_ACC_LABELS_Y), "Number", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)

        page.insert_text((constants.P1_ACC_NAME_X, constants.P1_ACC_VALUES_Y), data.get("account_name", ""), fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P1_SORTCODE_X, constants.P1_ACC_VALUES_Y), data.get("sortcode", ""), fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P1_ACC_NUMBER_X, constants.P1_ACC_VALUES_Y), data.get("account_number", ""), fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P1_SHEET_NUMBER_X, constants.P1_ACC_VALUES_Y), str(layout.sheet_number), fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_BODY)

        # Table Header Banner
        page.insert_image(pymupdf.Rect(constants.P1_TABLE_BANNER_BBOX), filename=self.table_banner_path)
        table_title = data.get("account_type_title", "Your Basic Bank Account  details")
        page.insert_text(constants.P1_TABLE_TITLE_ORIGIN, table_title, fontname=constants.FONT_BOLD, fontsize=constants.SIZE_HEADER_LARGE)

        # Table Column Headers
        page.insert_text((constants.P1_COL_DATE_X, constants.P1_COL_HEADERS_Y), "Date", fontname=constants.FONT_BOLD_ITALIC, fontsize=constants.SIZE_TABLE)
        page.insert_text((constants.P1_COL_TYPE_DETAILS_X, constants.P1_COL_HEADERS_Y), "Payment type and details", fontname=constants.FONT_BOLD_ITALIC, fontsize=constants.SIZE_TABLE)
        page.insert_text((constants.P1_COL_PAID_OUT_X, constants.P1_COL_HEADERS_Y), "£ Paid out", fontname=constants.FONT_BOLD_ITALIC, fontsize=constants.SIZE_TABLE)
        page.insert_text((constants.P1_COL_PAID_IN_X, constants.P1_COL_HEADERS_Y), "£ Paid in", fontname=constants.FONT_BOLD_ITALIC, fontsize=constants.SIZE_TABLE)
        page.insert_text((constants.P1_COL_BALANCE_X, constants.P1_COL_HEADERS_Y), "£ Balance", fontname=constants.FONT_BOLD_ITALIC, fontsize=constants.SIZE_TABLE)

        # Balance Brought Forward
        bf_date = data.get("brought_forward_date", "")
        if bf_date:
            page.insert_text((constants.P1_DATA_DATE_X, constants.P1_BROUGHT_FORWARD_Y), bf_date, fontname=constants.FONT_BOLD, fontsize=constants.SIZE_TABLE)
        page.insert_text((constants.P1_DATA_DESC_X, constants.P1_BROUGHT_FORWARD_Y), "BALANCE BROUGHT FORWARD", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_TABLE)
        
        bf_str = self.format_money(layout.brought_forward_balance)
        bf_len = self.font_bold.text_length(bf_str, fontsize=constants.SIZE_TABLE)
        page.insert_text((constants.P1_DATA_BALANCE_RIGHT_EDGE - bf_len, constants.P1_BROUGHT_FORWARD_Y), bf_str, fontname=constants.FONT_BOLD, fontsize=constants.SIZE_TABLE)
        if layout.brought_forward_is_od:
            page.insert_text((constants.P1_DATA_OD_FLAG_X, constants.P1_BROUGHT_FORWARD_Y), "D", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_TABLE)

        # Transactions
        self.draw_transactions(page, layout, is_p1=True)

        # Balance Carried Forward
        if layout.has_fscs:
            cf_date = data.get("carried_forward_date", "")
            if cf_date:
                page.insert_text((constants.P1_DATA_DATE_X, layout.carried_forward_y), cf_date, fontname=constants.FONT_BOLD, fontsize=constants.SIZE_TABLE)
        page.insert_text((constants.P1_DATA_DESC_X, layout.carried_forward_y), "BALANCE CARRIED FORWARD", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_TABLE)
        cf_str = self.format_money(layout.carried_forward_balance)
        cf_len = self.font_bold.text_length(cf_str, fontsize=constants.SIZE_TABLE)
        page.insert_text((constants.P1_DATA_BALANCE_RIGHT_EDGE - cf_len, layout.carried_forward_y), cf_str, fontname=constants.FONT_BOLD, fontsize=constants.SIZE_TABLE)
        if layout.carried_forward_is_od:
            page.insert_text((constants.P1_DATA_OD_FLAG_X, layout.carried_forward_y), "D", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_TABLE)

        # FSCS Block if present
        if layout.has_fscs:
            self.draw_fscs_block(page, is_p1=True, top_y=layout.fscs_y, data=data)

        # Branch Address
        branch_addr = data.get("branch_address", "65 Cornmarket Street Oxford Oxfordshire OX1 3HY")
        page.insert_text(constants.BRANCH_ADDRESS_ORIGIN, branch_addr, fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_BODY)

    def draw_continuation_page(self, page: pymupdf.Page, data: Dict[str, Any], layout: PageLayout):
        self.draw_common_header(page, is_p1=False, data=data)

        # Statement Period
        page.insert_text(constants.P2_PERIOD_ORIGIN, data.get("statement_period", ""), fontname=constants.FONT_BOLD, fontsize=constants.SIZE_HEADER_LARGE)

        # Account details headers & values
        page.insert_text((constants.P2_ACC_NAME_X, constants.P2_ACC_LABELS_Y), "Account", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P2_ACC_NAME_WORD2_X, constants.P2_ACC_LABELS_Y), "Name", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P2_SORTCODE_X, constants.P2_ACC_LABELS_Y), "Sortcode", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P2_ACC_NUMBER_X, constants.P2_ACC_LABELS_Y), "Account", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P2_ACC_NUMBER_WORD2_X, constants.P2_ACC_LABELS_Y), "Number", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P2_SHEET_LABEL_X, constants.P2_ACC_LABELS_Y), "Sheet", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P2_SHEET_NUMBER_WORD2_X, constants.P2_ACC_LABELS_Y), "Number", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)

        page.insert_text((constants.P2_ACC_NAME_X, constants.P2_ACC_VALUES_Y), data.get("account_name", ""), fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P2_SORTCODE_X, constants.P2_ACC_VALUES_Y), data.get("sortcode", ""), fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P2_ACC_NUMBER_X, constants.P2_ACC_VALUES_Y), data.get("account_number", ""), fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_BODY)
        page.insert_text((constants.P2_SHEET_NUMBER_X, constants.P2_ACC_VALUES_Y), str(layout.sheet_number), fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_BODY)

        # Table Header Banner
        page.insert_image(pymupdf.Rect(constants.P2_TABLE_BANNER_BBOX), filename=self.table_banner_path)
        table_title = data.get("account_type_title", "Your Basic Bank Account  details")
        page.insert_text(constants.P2_TABLE_TITLE_ORIGIN, table_title, fontname=constants.FONT_BOLD, fontsize=constants.SIZE_HEADER_LARGE)

        # Table Column Headers
        page.insert_text((constants.P2_COL_DATE_X, constants.P2_COL_HEADERS_Y), "Date", fontname=constants.FONT_BOLD_ITALIC, fontsize=constants.SIZE_TABLE)
        page.insert_text((constants.P2_COL_TYPE_DETAILS_X, constants.P2_COL_HEADERS_Y), "Payment type and details", fontname=constants.FONT_BOLD_ITALIC, fontsize=constants.SIZE_TABLE)
        page.insert_text((constants.P2_COL_PAID_OUT_X, constants.P2_COL_HEADERS_Y), "£ Paid out", fontname=constants.FONT_BOLD_ITALIC, fontsize=constants.SIZE_TABLE)
        page.insert_text((constants.P2_COL_PAID_IN_X, constants.P2_COL_HEADERS_Y), "£ Paid in", fontname=constants.FONT_BOLD_ITALIC, fontsize=constants.SIZE_TABLE)
        page.insert_text((constants.P2_COL_BALANCE_X, constants.P2_COL_HEADERS_Y), "£ Balance", fontname=constants.FONT_BOLD_ITALIC, fontsize=constants.SIZE_TABLE)

        # Balance Brought Forward
        page.insert_text((constants.P2_DATA_DESC_X, constants.P2_BROUGHT_FORWARD_Y), "BALANCE BROUGHT FORWARD", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_TABLE)
        bf_str = self.format_money(layout.brought_forward_balance)
        bf_len = self.font_bold.text_length(bf_str, fontsize=constants.SIZE_TABLE)
        page.insert_text((constants.P2_DATA_BALANCE_RIGHT_EDGE - bf_len, constants.P2_BROUGHT_FORWARD_Y), bf_str, fontname=constants.FONT_BOLD, fontsize=constants.SIZE_TABLE)
        if layout.brought_forward_is_od:
            page.insert_text((constants.P2_DATA_OD_FLAG_X, constants.P2_BROUGHT_FORWARD_Y), "D", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_TABLE)

        # Transactions
        self.draw_transactions(page, layout, is_p1=False)

        # Balance Carried Forward
        if layout.has_fscs:
            cf_date = data.get("carried_forward_date", "")
            if cf_date:
                page.insert_text((constants.P2_DATA_DATE_X, layout.carried_forward_y), cf_date, fontname=constants.FONT_BOLD, fontsize=constants.SIZE_TABLE)
        page.insert_text((constants.P2_DATA_DESC_X, layout.carried_forward_y), "BALANCE CARRIED FORWARD", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_TABLE)
        cf_str = self.format_money(layout.carried_forward_balance)
        cf_len = self.font_bold.text_length(cf_str, fontsize=constants.SIZE_TABLE)
        page.insert_text((constants.P2_DATA_BALANCE_RIGHT_EDGE - cf_len, layout.carried_forward_y), cf_str, fontname=constants.FONT_BOLD, fontsize=constants.SIZE_TABLE)
        if layout.carried_forward_is_od:
            page.insert_text((constants.P2_DATA_OD_FLAG_X, layout.carried_forward_y), "D", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_TABLE)

        # FSCS Block if present
        if layout.has_fscs:
            self.draw_fscs_block(page, is_p1=False, top_y=layout.fscs_y, data=data)

        # Branch Address
        branch_addr = data.get("branch_address", "65 Cornmarket Street Oxford Oxfordshire OX1 3HY")
        page.insert_text(constants.BRANCH_ADDRESS_ORIGIN, branch_addr, fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_BODY)

    def draw_transactions(self, page: pymupdf.Page, layout: PageLayout, is_p1: bool):
        date_x = constants.P1_DATA_DATE_X if is_p1 else constants.P2_DATA_DATE_X
        type_x = constants.P1_DATA_TYPE_X if is_p1 else constants.P2_DATA_TYPE_X
        desc_x = constants.P1_DATA_DESC_X if is_p1 else constants.P2_DATA_DESC_X
        balance_right_edge = constants.P1_DATA_BALANCE_RIGHT_EDGE if is_p1 else constants.P2_DATA_BALANCE_RIGHT_EDGE
        od_flag_x = constants.P1_DATA_OD_FLAG_X if is_p1 else constants.P2_DATA_OD_FLAG_X

        for tx, ty in layout.transactions:
            # First line: Date & Type
            if tx.date:
                page.insert_text((date_x, ty), tx.date, fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_TABLE)
            if tx.type:
                page.insert_text((type_x, ty), tx.type, fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_TABLE)

            # Description lines
            for line_idx, line_text in enumerate(tx.description):
                page.insert_text((desc_x, ty + line_idx * constants.P1_TX_LINE_STEP), line_text, fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_TABLE)

            # Figures on the last line of the description
            last_line_y = ty + (len(tx.description) - 1) * constants.P1_TX_LINE_STEP

            if tx.paid_out is not None:
                out_str = self.format_money(tx.paid_out)
                out_len = self.font_roman.text_length(out_str, fontsize=constants.SIZE_TABLE)
                # Right edge: ~389.60 on p1, 388.70 on p2+
                out_right = 389.60 if is_p1 else 388.70
                page.insert_text((out_right - out_len, last_line_y), out_str, fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_TABLE)

            if tx.paid_in is not None:
                in_str = self.format_money(tx.paid_in)
                in_len = self.font_roman.text_length(in_str, fontsize=constants.SIZE_TABLE)
                in_right = 471.90 if is_p1 else 471.00
                page.insert_text((in_right - in_len, last_line_y), in_str, fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_TABLE)

            if tx.show_balance and tx.balance is not None:
                bal_str = self.format_money(tx.balance)
                bal_len = self.font_roman.text_length(bal_str, fontsize=constants.SIZE_TABLE)
                page.insert_text((balance_right_edge - bal_len, last_line_y), bal_str, fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_TABLE)
                if tx.is_od:
                    page.insert_text((od_flag_x, last_line_y), "D", fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_TABLE)

    def draw_fscs_block(self, page: pymupdf.Page, is_p1: bool, top_y: float, data: Dict[str, Any]):
        banner_x0 = 49.70 if is_p1 else 48.80
        banner_x1 = banner_x0 + constants.FSCS_BANNER_WIDTH
        page.insert_image(pymupdf.Rect(banner_x0, top_y, banner_x1, top_y + constants.FSCS_BANNER_HEIGHT), filename=self.table_banner_path)

        # Title
        page.insert_text((banner_x0 + 3.90, top_y + 15.08), "Information about the Financial Services Compensation Scheme", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_HEADER_LARGE)

        # 4 text lines (fontsize 9.0)
        fscs_lines = [
            "Your deposit is eligible for protection under the Financial Services Compensation Scheme (FSCS).  For further information",
            "about the compensation provided by the FSCS, refer to the FSCS website at www.FSCS.org.uk, call into your nearest branch",
            "or call your telephone banking service.  Further details can be found on the FSCS Information Sheet and Exclusions List",
            "which is available on our website (www.hsbc.co.uk)."
        ]
        line_start_y = top_y + 51.98
        for i, line in enumerate(fscs_lines):
            page.insert_text((banner_x0 + 3.90, line_start_y + i * 10.80), line, fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_BODY)

        # Top border line
        table_top_y = top_y + 106.20
        page.draw_line(pymupdf.Point(banner_x0, table_top_y), pymupdf.Point(banner_x0 + 513.30, table_top_y), color=constants.COLOR_BLACK, width=1.20)

        # Headers (Credit Interest Rates / Overdraft Interest Rates)
        headers_y = top_y + 127.28
        page.insert_text((banner_x0 + 3.60, headers_y), "Credit Interest Rates", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)
        page.insert_text((banner_x0 + 264.60, top_y + 117.98), "Overdraft", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)
        page.insert_text((banner_x0 + 264.60, headers_y), "Interest Rates", fontname=constants.FONT_BOLD, fontsize=constants.SIZE_BODY)

        # Subheaders (balance variable / EAR / AER)
        page.insert_text((banner_x0 + 157.50, top_y + 126.08), "balance", fontname=constants.FONT_BOLD_ITALIC, fontsize=constants.SIZE_TABLE)
        page.insert_text((banner_x0 + 222.30, top_y + 116.78), "AER", fontname=constants.FONT_BOLD_ITALIC, fontsize=constants.SIZE_TABLE)
        page.insert_text((banner_x0 + 208.50, top_y + 126.08), "variable", fontname=constants.FONT_BOLD_ITALIC, fontsize=constants.SIZE_TABLE)

        page.insert_text((banner_x0 + 426.60, top_y + 126.08), "balance", fontname=constants.FONT_BOLD_ITALIC, fontsize=constants.SIZE_TABLE)
        page.insert_text((banner_x0 + 496.20, top_y + 116.78), "EAR", fontname=constants.FONT_BOLD_ITALIC, fontsize=constants.SIZE_TABLE)
        page.insert_text((banner_x0 + 482.40, top_y + 126.08), "variable", fontname=constants.FONT_BOLD_ITALIC, fontsize=constants.SIZE_TABLE)

        # Table divider lines
        div_y = top_y + 130.50
        page.draw_line(pymupdf.Point(banner_x0, div_y), pymupdf.Point(banner_x0 + 241.80, div_y), color=constants.COLOR_BLACK, width=1.20)
        page.draw_line(pymupdf.Point(banner_x0 + 261.00, div_y), pymupdf.Point(banner_x0 + 512.40, div_y), color=constants.COLOR_BLACK, width=1.20)

        # Rates details
        page.insert_text((banner_x0 + 0.90, top_y + 138.38), "Credit interest is not paid", fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_TABLE)

        overdraft_rates_type = data.get("overdraft_rates_type", "tiered")
        if overdraft_rates_type == "arranged_zero":
            page.insert_text((banner_x0 + 264.60, top_y + 142.00), "Arranged Overdraft interest", fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_TABLE)
            page.insert_text((banner_x0 + 487.80, top_y + 142.00), "0.00%", fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_TABLE)
        else:
            page.insert_text((banner_x0 + 360.30, top_y + 141.98), "upto", fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_TABLE)
            page.insert_text((banner_x0 + 449.70, top_y + 141.98), "25", fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_TABLE)
            page.insert_text((banner_x0 + 487.80, top_y + 141.98), "0.00%", fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_TABLE)

            page.insert_text((banner_x0 + 360.00, top_y + 155.18), "over", fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_TABLE)
            page.insert_text((banner_x0 + 449.70, top_y + 155.18), "25", fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_TABLE)
            page.insert_text((banner_x0 + 483.30, top_y + 155.18), "39.90%", fontname=constants.FONT_REGULAR, fontsize=constants.SIZE_TABLE)

    def generate(self, data: Dict[str, Any], output_path: str):
        """Builds and saves the complete statement PDF."""
        # 1. Run Financial Engine
        fin = FinancialEngine.calculate_statement(
            opening_balance=data["opening_balance"],
            transactions=data["transactions"]
        )

        # 2. Run Layout Engine
        pages_layout = LayoutEngine.paginate(
            transactions=fin["transactions"],
            opening_balance=fin["opening_balance"],
            start_sheet_number=data.get("start_sheet_number", 1)
        )

        # 3. Create Document
        doc = pymupdf.open()

        for layout in pages_layout:
            page = doc.new_page(width=constants.PAGE_WIDTH, height=constants.PAGE_HEIGHT)
            if layout.is_page_one:
                self.draw_page_1(page, data, layout, fin)
            else:
                self.draw_continuation_page(page, data, layout)

        # 4. Append static Terms & Conditions page
        if os.path.exists(self.terms_template_path):
            terms_doc = pymupdf.open(self.terms_template_path)
            doc.insert_pdf(terms_doc)

        doc.save(output_path)
        print(f"Statement generated successfully: {output_path} ({len(doc)} pages)")
