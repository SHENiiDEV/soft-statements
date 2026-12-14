"""Starling Bank Statement PDF Generator (Pixel-Perfect)"""

import os
import json
import pymupdf
from decimal import Decimal
from typing import List, Optional

from starling.models import StatementData, Transaction
from starling.engine import process_financials, paginate_statement, format_currency
from starling.constants import (
    PAGE_WIDTH, PAGE_HEIGHT, LEFT_MARGIN, RIGHT_MARGIN,
    COLOR_WHITE, COLOR_BLACK, COLOR_STARLING_PURPLE, COLOR_BOX_BG, COLOR_DIVIDER_LINE,
    FONT_REGULAR_PATH, FONT_MEDIUM_PATH, FONT_BOLD_PATH,
    RIGHT_EDGE_HEADER, RIGHT_EDGE_ACCOUNT_DETAILS, RIGHT_EDGE_SUMMARY,
    COL_DATE_X, COL_TYPE_X, COL_TRANSACTION_X,
    COL_IN_RIGHT_EDGE, COL_OUT_RIGHT_EDGE, COL_BALANCE_RIGHT_EDGE,
    TABLE_HEADER_UNDERLINE_Y, PAGE1_FIRST_ROW_Y, PAGE1_TRANSACTION_START_Y,
    CONT_PAGE_FIRST_ROW_Y, ROW_HEIGHT_STEP,
    FOOTER_PARAGRAPH_1, FOOTER_PARAGRAPH_2
)

class StarlingStatementGenerator:
    def __init__(self, logo_json_path: str = "assets/starling_logo_paths.json",
                 fscs_badge_path: str = "assets/images/fscs_badge.jpeg"):
        self.logo_json_path = logo_json_path
        self.fscs_badge_path = fscs_badge_path
        
        # Load fonts for measurement and insertion
        self.font_reg = pymupdf.Font(fontfile=FONT_REGULAR_PATH)
        self.font_med = pymupdf.Font(fontfile=FONT_MEDIUM_PATH)
        self.font_bold = pymupdf.Font(fontfile=FONT_BOLD_PATH)
        
        # Load logo paths
        with open(self.logo_json_path) as f:
            self.logo_paths = json.load(f)

    def _draw_logo(self, page: pymupdf.Page):
        """Draw the exact vector Starling Bank logo."""
        shape = page.new_shape()
        for letter in self.logo_paths:
            fill = tuple(letter["fill"])
            for item in letter["items"]:
                itype = item[0]
                if itype == "l":
                    shape.draw_line(pymupdf.Point(item[1][0], item[1][1]), pymupdf.Point(item[2][0], item[2][1]))
                elif itype == "re":
                    shape.draw_rect(pymupdf.Rect(item[1]))
                elif itype == "c":
                    shape.draw_bezier(
                        pymupdf.Point(item[1][0], item[1][1]),
                        pymupdf.Point(item[2][0], item[2][1]),
                        pymupdf.Point(item[3][0], item[3][1]),
                        pymupdf.Point(item[4][0], item[4][1])
                    )
            shape.finish(fill=fill, color=None, width=0)
        shape.commit()

    def _draw_header_contact(self, page: pymupdf.Page):
        """Draw top-right customer service info."""
        t1 = "24hr Customer Service: 0207 930 4450"
        t2 = "www.starlingbank.com"
        
        page.insert_text(pymupdf.Point(385.03, 39.16), t1, fontsize=10.0,
                         fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(451.76, 52.16), t2, fontsize=10.0,
                         fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)

    def _draw_footer(self, page: pymupdf.Page, page_num: int):
        """Draw bottom legal footer and page number."""
        # Paragraph 1
        page.insert_text(pymupdf.Point(29.14, 769.76), FOOTER_PARAGRAPH_1[0],
                         fontsize=6.37, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(29.14, 777.76), FOOTER_PARAGRAPH_1[1],
                         fontsize=6.37, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(29.14, 786.76), FOOTER_PARAGRAPH_1[2],
                         fontsize=6.37, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)

        # Paragraph 2
        page.insert_text(pymupdf.Point(29.14, 803.76), FOOTER_PARAGRAPH_2[0],
                         fontsize=6.37, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(29.14, 811.76), FOOTER_PARAGRAPH_2[1],
                         fontsize=6.37, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(29.14, 820.76), FOOTER_PARAGRAPH_2[2],
                         fontsize=6.37, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(29.14, 828.76), FOOTER_PARAGRAPH_2[3],
                         fontsize=6.37, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)

        # Page number
        page.insert_text(pymupdf.Point(555.42, 829.89), str(page_num),
                         fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)

    def _draw_page1_meta(self, page: pymupdf.Page, statement: StatementData):
        """Draw address, account info, summary box, and FSCS badge."""
        # 1. Customer Address
        page.insert_text(pymupdf.Point(30.00, 93.00), statement.customer_address.recipient_name,
                         fontsize=12.0, fontname="NotoSans-Medium", fontfile=FONT_MEDIUM_PATH, color=COLOR_BLACK)
        
        y_addr = 105.00
        for line in statement.customer_address.lines:
            page.insert_text(pymupdf.Point(30.00, y_addr), line,
                             fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)
            y_addr += 12.00

        # Address / Account separator line
        shape = page.new_shape()
        shape.draw_line(pymupdf.Point(30.00, 165.00), pymupdf.Point(284.26, 165.00))
        shape.finish(color=COLOR_DIVIDER_LINE, width=0.5)
        shape.commit()

        # 2. Account Details Block
        acc_fields = [
            ("Account Name:", statement.account_details.account_name, 182.00),
            ("IBAN:", statement.account_details.iban, 194.00),
            ("BIC:", statement.account_details.bic, 206.00),
            ("Sort code:", statement.account_details.sort_code, 218.00),
            ("Account Number:", statement.account_details.account_number, 230.00),
        ]
        for label, val, y_pos in acc_fields:
            # Label
            page.insert_text(pymupdf.Point(30.00, y_pos), label,
                             fontsize=8.0, fontname="NotoSans-Medium", fontfile=FONT_MEDIUM_PATH, color=COLOR_BLACK)
            # Value right-aligned
            vx = RIGHT_EDGE_ACCOUNT_DETAILS - self.font_reg.text_length(val, fontsize=8.0)
            page.insert_text(pymupdf.Point(vx, y_pos), val,
                             fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)

        # 3. Summary Box
        shape = page.new_shape()
        # Background rect
        summary_rect = pymupdf.Rect(307.64, 90.00, 561.89, 210.00)
        shape.draw_rect(summary_rect)
        shape.finish(fill=COLOR_BOX_BG, color=COLOR_BOX_BG, width=0.5)
        
        # Divider lines inside summary box
        for y_div in [139.00, 161.00, 183.00]:
            shape.draw_line(pymupdf.Point(312.64, y_div), pymupdf.Point(556.89, y_div))
            shape.finish(color=COLOR_DIVIDER_LINE, width=0.5)
        shape.commit()

        # Summary Header
        page.insert_text(pymupdf.Point(312.64, 110.00), "Summary",
                         fontsize=12.0, fontname="NotoSans-Medium", fontfile=FONT_MEDIUM_PATH, color=COLOR_BLACK)
        period_str = f"{statement.start_date} - {statement.end_date}"
        px = RIGHT_EDGE_SUMMARY - self.font_med.text_length(period_str, fontsize=10.0)
        page.insert_text(pymupdf.Point(px, 110.00), period_str,
                         fontsize=10.0, fontname="NotoSans-Medium", fontfile=FONT_MEDIUM_PATH, color=COLOR_BLACK)

        # Summary Rows
        sum_rows = [
            ("Opening Balance", format_currency(statement.opening_balance), 134.00),
            ("Payments In", format_currency(statement.total_in), 156.00),
            ("Payments Out", format_currency(statement.total_out), 178.00),
            ("Closing Balance", format_currency(statement.closing_balance), 200.00),
        ]
        for label, val_str, y_pos in sum_rows:
            page.insert_text(pymupdf.Point(312.64, y_pos), label,
                             fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)
            vx = RIGHT_EDGE_SUMMARY - self.font_reg.text_length(val_str, fontsize=8.0)
            page.insert_text(pymupdf.Point(vx, y_pos), val_str,
                             fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)

        # 4. FSCS Protection Box
        shape = page.new_shape()
        fscs_rect = pymupdf.Rect(307.64, 210.00, 561.89, 250.00)
        shape.draw_rect(fscs_rect)
        shape.finish(color=COLOR_BOX_BG, width=0.5)
        shape.commit()

        # Insert FSCS Image badge
        if os.path.exists(self.fscs_badge_path):
            badge_rect = pymupdf.Rect(308.18, 217.39, 328.60, 244.24)
            page.insert_image(badge_rect, filename=self.fscs_badge_path)

        page.insert_text(pymupdf.Point(340.92, 228.60), "Your deposit is eligible for protection by the",
                         fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(340.92, 240.60), "Financial Services Compensation Scheme.",
                         fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)

        # 5. Statement Main Title
        title_str = f"{statement.start_date} - {statement.end_date} Statement"
        page.insert_text(pymupdf.Point(30.00, 283.00), title_str,
                         fontsize=14.0, fontname="NotoSans-Medium", fontfile=FONT_MEDIUM_PATH, color=COLOR_BLACK)

        # 6. Table Header
        page.insert_text(pymupdf.Point(COL_DATE_X, 315.00), "DATE",
                         fontsize=8.0, fontname="NotoSans-Medium", fontfile=FONT_MEDIUM_PATH, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(COL_TYPE_X, 315.00), "TYPE",
                         fontsize=8.0, fontname="NotoSans-Medium", fontfile=FONT_MEDIUM_PATH, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(COL_TRANSACTION_X, 315.00), "TRANSACTION",
                         fontsize=8.0, fontname="NotoSans-Medium", fontfile=FONT_MEDIUM_PATH, color=COLOR_BLACK)
        
        in_x = COL_IN_RIGHT_EDGE - self.font_med.text_length("IN", fontsize=8.0)
        page.insert_text(pymupdf.Point(in_x, 315.00), "IN",
                         fontsize=8.0, fontname="NotoSans-Medium", fontfile=FONT_MEDIUM_PATH, color=COLOR_BLACK)

        out_x = COL_OUT_RIGHT_EDGE - self.font_med.text_length("OUT", fontsize=8.0)
        page.insert_text(pymupdf.Point(out_x, 315.00), "OUT",
                         fontsize=8.0, fontname="NotoSans-Medium", fontfile=FONT_MEDIUM_PATH, color=COLOR_BLACK)

        # Multi-line column header for END OF DAY ACCOUNT BALANCE
        page.insert_text(pymupdf.Point(519.05, 303.00), "END OF DAY",
                         fontsize=8.0, fontname="NotoSans-Medium", fontfile=FONT_MEDIUM_PATH, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(527.74, 315.00), "ACCOUNT",
                         fontsize=8.0, fontname="NotoSans-Medium", fontfile=FONT_MEDIUM_PATH, color=COLOR_BLACK)
        page.insert_text(pymupdf.Point(530.27, 327.00), "BALANCE",
                         fontsize=8.0, fontname="NotoSans-Medium", fontfile=FONT_MEDIUM_PATH, color=COLOR_BLACK)

        # Header underline
        shape = page.new_shape()
        shape.draw_line(pymupdf.Point(30.00, TABLE_HEADER_UNDERLINE_Y), pymupdf.Point(RIGHT_MARGIN, TABLE_HEADER_UNDERLINE_Y))
        shape.finish(color=COLOR_BLACK, width=0.5)
        shape.commit()

        # 7. OPENING BALANCE row
        page.insert_text(pymupdf.Point(COL_TYPE_X, PAGE1_FIRST_ROW_Y), "OPENING BALANCE",
                         fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)
        op_bal_str = format_currency(statement.opening_balance)
        bx = COL_BALANCE_RIGHT_EDGE - self.font_reg.text_length(op_bal_str, fontsize=8.0)
        page.insert_text(pymupdf.Point(bx, PAGE1_FIRST_ROW_Y), op_bal_str,
                         fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)

    def _draw_transaction_row(self, page: pymupdf.Page, tx: Transaction, y_pos: float):
        """Draw a single transaction row."""
        # Date
        page.insert_text(pymupdf.Point(COL_DATE_X, y_pos), tx.date,
                         fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)
        
        # Type
        page.insert_text(pymupdf.Point(COL_TYPE_X, y_pos), tx.type,
                         fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)
        
        # Description
        page.insert_text(pymupdf.Point(COL_TRANSACTION_X, y_pos), tx.description,
                         fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)
        
        # Amount In
        if tx.amount_in is not None and tx.amount_in > Decimal("0.00"):
            in_str = format_currency(tx.amount_in)
            ix = COL_IN_RIGHT_EDGE - self.font_reg.text_length(in_str, fontsize=8.0)
            page.insert_text(pymupdf.Point(ix, y_pos), in_str,
                             fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)
            
        # Amount Out
        if tx.amount_out is not None and tx.amount_out > Decimal("0.00"):
            out_str = format_currency(tx.amount_out)
            ox = COL_OUT_RIGHT_EDGE - self.font_reg.text_length(out_str, fontsize=8.0)
            page.insert_text(pymupdf.Point(ox, y_pos), out_str,
                             fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)
            
        # End of Day Balance
        if tx.is_last_of_day and tx.balance is not None:
            bal_str = format_currency(tx.balance)
            bx = COL_BALANCE_RIGHT_EDGE - self.font_reg.text_length(bal_str, fontsize=8.0)
            page.insert_text(pymupdf.Point(bx, y_pos), bal_str,
                             fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)

    def _draw_interest_section(self, page: pymupdf.Page, statement: StatementData, y_line: float):
        """Draw separator line and interest details."""
        # Separator line
        shape = page.new_shape()
        shape.draw_line(pymupdf.Point(30.00, y_line), pymupdf.Point(RIGHT_MARGIN, y_line))
        shape.finish(color=COLOR_BLACK, width=0.5)
        shape.commit()

        # Left text block
        y_text = y_line + 17.00
        left_lines = [
            "Interest will be payable to you each day your",
            "Account is in credit. We charge interest each",
            "day you are overdrawn. We calculate interest",
            "on your end of day account balance. For",
            "further information about our interest rates,",
            "refer to www.starlingbank.com/legal"
        ]
        for line in left_lines:
            page.insert_text(pymupdf.Point(30.00, y_text), line,
                             fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)
            y_text += 12.00

        # Right table
        # Header title
        page.insert_text(pymupdf.Point(230.00, y_line + 18.00),
                         f"Date range applicable: {statement.start_date} - {statement.end_date}",
                         fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)

        # Columns
        col_headers_l1 = [
            (230.00, "Interest rate paid on"),
            (329.00, "%AER"),
            (379.00, "%Gross"),
            (429.00, "Interest rate charged"),
            (534.00, "%APR"),
        ]
        col_headers_l2 = [
            (230.00, "Account Balance"),
            (329.00, "Variable"),
            (379.00, "Variable"),
            (429.00, "on Account Balance"),
            (534.00, "Variable"),
        ]
        for x, text in col_headers_l1:
            page.insert_text(pymupdf.Point(x, y_line + 30.00), text,
                             fontsize=8.0, fontname="NotoSans-Medium", fontfile=FONT_MEDIUM_PATH, color=COLOR_BLACK)
        for x, text in col_headers_l2:
            page.insert_text(pymupdf.Point(x, y_line + 42.00), text,
                             fontsize=8.0, fontname="NotoSans-Medium", fontfile=FONT_MEDIUM_PATH, color=COLOR_BLACK)

        # Values row
        val_row = [
            (230.00, "£0.00 - unlimited"),
            (329.00, "0.00%"),
            (379.00, "0.00%"),
            (429.00, "Less than £0"),
            (534.00, "0.00%"),
        ]
        for x, text in val_row:
            page.insert_text(pymupdf.Point(x, y_line + 57.00), text,
                             fontsize=8.0, fontname="NotoSans-Regular", fontfile=FONT_REGULAR_PATH, color=COLOR_BLACK)

    def generate(self, statement: StatementData, output_path: str = "generated_statement.pdf"):
        """Generate the complete pixel-perfect Starling statement PDF."""
        # 1. Process financials and pagination
        statement = process_financials(statement)
        pages_tx = paginate_statement(statement)

        doc = pymupdf.open()

        total_pages = len(pages_tx)
        for pno, tx_list in enumerate(pages_tx):
            page_num = pno + 1
            page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)

            # Draw white page background
            bg_shape = page.new_shape()
            bg_shape.draw_rect(pymupdf.Rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT))
            bg_shape.finish(fill=COLOR_WHITE, color=None, width=0)
            bg_shape.commit()

            # Logo & Contact header
            self._draw_logo(page)
            self._draw_header_contact(page)

            # Page 1 metadata & table header
            if page_num == 1:
                self._draw_page1_meta(page, statement)
                y_pos = PAGE1_TRANSACTION_START_Y
            else:
                y_pos = CONT_PAGE_FIRST_ROW_Y

            # Draw transaction rows
            for tx in tx_list:
                self._draw_transaction_row(page, tx, y_pos)
                y_pos += ROW_HEIGHT_STEP

            # Last page interest section
            if page_num == total_pages:
                if len(tx_list) > 0:
                    y_line = y_pos - ROW_HEIGHT_STEP + 8.00
                else:
                    y_line = CONT_PAGE_FIRST_ROW_Y + 8.00
                self._draw_interest_section(page, statement, y_line)

            # Legal footer
            self._draw_footer(page, page_num)

        doc.save(output_path)
        doc.close()
        print(f"Statement generated successfully: {output_path}")
