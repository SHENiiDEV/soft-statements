"""
generator.py - Pixel-Perfect LHV Statement PDF Generator using PyMuPDF.
"""

import pymupdf
from decimal import Decimal
from typing import List, Optional
import constants
from engine import (
    Transaction,
    StatementMetadata,
    FinancialEngine,
    LayoutEngine,
    format_currency_amount
)

class LHVStatementGenerator:
    def __init__(self):
        # Preload font metrics
        self.font_reg = pymupdf.Font(fontfile=constants.FONT_PATH_REGULAR)
        self.font_bold = pymupdf.Font(fontfile=constants.FONT_PATH_BOLD)
        self.font_semibold = pymupdf.Font(fontfile=constants.FONT_PATH_SEMIBOLD)

    def generate(self, metadata: StatementMetadata, transactions: List[Transaction], output_pdf_path: str):
        doc = pymupdf.open()
        
        has_balances = metadata.opening_balance is not None

        # Paginate transactions
        pages_plan = LayoutEngine.paginate(transactions, has_balances=has_balances)
        total_pages = len(pages_plan)

        # Calculate turnovers
        debit_turnover, credit_turnover = FinancialEngine.calculate_turnovers(transactions)
        closing_balance = (
            metadata.opening_balance + debit_turnover + credit_turnover
            if has_balances else None
        )

        for p_idx, plan in enumerate(pages_plan):
            page_num = p_idx + 1
            page = doc.new_page(width=constants.PAGE_WIDTH, height=constants.PAGE_HEIGHT)
            
            # Register fonts on this page
            page.insert_font(fontname="F_REG", fontfile=constants.FONT_PATH_REGULAR)
            page.insert_font(fontname="F_BOLD", fontfile=constants.FONT_PATH_BOLD)
            page.insert_font(fontname="F_SBOLD", fontfile=constants.FONT_PATH_SEMIBOLD)

            # Draw Logo
            self._draw_logo(page)

            # Draw Header Texts
            self._draw_header(page, metadata, is_first_page=(page_num == 1))

            # Draw Table Header
            if page_num == 1:
                self._draw_table_header(page, metadata.currency)
                start_y = constants.TABLE_HEADER_BOTTOM_Y
            else:
                # Continuation page table header
                start_y = self._draw_continuation_table_header(page, metadata.currency)

            # Draw Transactions
            current_y = start_y
            if page_num == 1 and has_balances:
                current_y = self._draw_opening_balance(page, metadata.opening_balance, current_y)

            txs = plan["transactions"]
            for i, tx in enumerate(txs):
                is_last_in_table = plan["has_turnover"] and (i == len(txs) - 1)
                row_bottom_y = self._draw_transaction_row(page, tx, current_y, is_last_in_table)
                current_y = row_bottom_y

            # Draw Turnovers if on last page
            if plan["has_turnover"]:
                current_y = self._draw_turnovers(
                    page, debit_turnover, credit_turnover, current_y, closing_balance=closing_balance
                )

            # Draw Footer
            self._draw_footer(page, page_num, total_pages)

        doc.save(output_pdf_path)
        doc.close()
        return output_pdf_path

    def _draw_logo(self, page: pymupdf.Page):
        """Draw vector LHV logo exactly using the 24-point polygon."""
        shape = page.new_shape()
        shape.draw_polyline([pymupdf.Point(x, y) for x, y in constants.LOGO_POLYGON])
        shape.finish(
            fill=constants.COLOR_LOGO,
            color=None,
            fill_opacity=1.0,
            closePath=True,
            even_odd=False
        )
        shape.commit()

    def _draw_header(self, page: pymupdf.Page, metadata: StatementMetadata, is_first_page: bool):
        """Draw statement title, period, and company/account info."""
        if is_first_page:
            # "Account statement"
            page.insert_text(
                pymupdf.Point(418.875, constants.HEADER_TITLE_Y),
                "Account statement",
                fontname="F_BOLD",
                fontsize=constants.HEADER_TITLE_SIZE,
                color=constants.COLOR_BLACK
            )
            # "Period: ..."
            period_text = f"Period: {metadata.period_start} - {metadata.period_end}"
            page.insert_text(
                pymupdf.Point(420.7878, constants.HEADER_PERIOD_Y),
                period_text,
                fontname="F_REG",
                fontsize=constants.HEADER_PERIOD_SIZE,
                color=constants.COLOR_BLACK
            )

            # Company Name
            page.insert_text(
                pymupdf.Point(constants.LEFT_MARGIN, constants.COMPANY_NAME_Y),
                metadata.company_name,
                fontname="F_BOLD",
                fontsize=constants.COMPANY_NAME_SIZE,
                color=constants.COLOR_BLACK
            )

            # Address lines
            curr_y = constants.ADDRESS_START_Y
            for line in metadata.address_lines:
                page.insert_text(
                    pymupdf.Point(constants.LEFT_MARGIN, curr_y),
                    line,
                    fontname="F_REG",
                    fontsize=constants.ADDRESS_SIZE,
                    color=constants.COLOR_BLACK
                )
                curr_y += constants.ADDRESS_STEP_Y

            # Account metadata (right column)
            page.insert_text(
                pymupdf.Point(constants.METADATA_X, constants.METADATA_ACCOUNT_Y),
                f"Account: {metadata.account_number}",
                fontname="F_REG",
                fontsize=constants.METADATA_SIZE,
                color=constants.COLOR_BLACK
            )
            page.insert_text(
                pymupdf.Point(constants.METADATA_X, constants.METADATA_SWIFT_Y),
                f"SWIFT/BIC: {metadata.swift_bic}",
                fontname="F_REG",
                fontsize=constants.METADATA_SIZE,
                color=constants.COLOR_BLACK
            )
            page.insert_text(
                pymupdf.Point(constants.METADATA_X, constants.METADATA_REGISTRY_Y),
                f"Registry code: {metadata.registry_code} ",
                fontname="F_REG",
                fontsize=constants.METADATA_SIZE,
                color=constants.COLOR_BLACK
            )
        else:
            # Continuation page header
            page.insert_text(
                pymupdf.Point(418.875, constants.HEADER_TITLE_Y),
                "Account statement",
                fontname="F_BOLD",
                fontsize=constants.HEADER_TITLE_SIZE,
                color=constants.COLOR_BLACK
            )

    def _draw_table_header(self, page: pymupdf.Page, currency: str) -> float:
        """Draw table title and columns header for page 1."""
        # "Transactions (EUR)"
        page.insert_text(
            pymupdf.Point(constants.LEFT_MARGIN, constants.TABLE_TITLE_Y),
            f"Transactions ({currency})",
            fontname="F_BOLD",
            fontsize=constants.TABLE_TITLE_SIZE,
            color=constants.COLOR_BLACK
        )

        # Top line: y = 229.1998, thickness = 0.263
        self._draw_horizontal_line(page, 229.1998, constants.COLOR_BLACK, 0.263)

        # Column titles (baseline y = 251.1375)
        by = 251.1375
        sz = 7.5
        page.insert_text(pymupdf.Point(45.525, by), "Date", fontname="F_BOLD", fontsize=sz, color=constants.COLOR_BLACK)
        page.insert_text(pymupdf.Point(96.5625, by), "Sender/Receiver", fontname="F_BOLD", fontsize=sz, color=constants.COLOR_BLACK)
        page.insert_text(pymupdf.Point(239.4375, by), "Description/Reference no", fontname="F_BOLD", fontsize=sz, color=constants.COLOR_BLACK)
        
        # Bank reference no (2 lines: "Bank" above "reference no")
        page.insert_text(pymupdf.Point(459.1874, 241.3875), "Bank", fontname="F_BOLD", fontsize=sz, color=constants.COLOR_BLACK)
        page.insert_text(pymupdf.Point(430.5750, by), "reference no", fontname="F_BOLD", fontsize=sz, color=constants.COLOR_BLACK)

        page.insert_text(pymupdf.Point(519.4500, by), "Amount", fontname="F_BOLD", fontsize=sz, color=constants.COLOR_BLACK)

        # Bottom line: y = 257.9634, thickness = 0.262
        self._draw_horizontal_line(page, 257.9634, constants.COLOR_BLACK, 0.262)

        return constants.TABLE_HEADER_BOTTOM_Y

    def _draw_continuation_table_header(self, page: pymupdf.Page, currency: str) -> float:
        """Draw continuation table header."""
        top_y = 100.0
        self._draw_horizontal_line(page, top_y, constants.COLOR_BLACK, 0.263)
        by = top_y + 21.94
        sz = 7.5
        page.insert_text(pymupdf.Point(45.525, by), "Date", fontname="F_BOLD", fontsize=sz, color=constants.COLOR_BLACK)
        page.insert_text(pymupdf.Point(96.5625, by), "Sender/Receiver", fontname="F_BOLD", fontsize=sz, color=constants.COLOR_BLACK)
        page.insert_text(pymupdf.Point(239.4375, by), "Description/Reference no", fontname="F_BOLD", fontsize=sz, color=constants.COLOR_BLACK)
        page.insert_text(pymupdf.Point(459.1874, by - 9.75), "Bank", fontname="F_BOLD", fontsize=sz, color=constants.COLOR_BLACK)
        page.insert_text(pymupdf.Point(430.5750, by), "reference no", fontname="F_BOLD", fontsize=sz, color=constants.COLOR_BLACK)
        page.insert_text(pymupdf.Point(519.4500, by), "Amount", fontname="F_BOLD", fontsize=sz, color=constants.COLOR_BLACK)
        bottom_y = top_y + constants.TABLE_HEADER_HEIGHT
        self._draw_horizontal_line(page, bottom_y, constants.COLOR_BLACK, 0.262)
        return bottom_y

    def _draw_transaction_row(self, page: pymupdf.Page, tx: Transaction, y_top: float, is_last_in_table: bool) -> float:
        """Draw a single transaction row and return the bottom y coordinate."""
        row_h = tx.row_height + (1.288 if is_last_in_table else 0.0)
        y_bottom = y_top + row_h
        base_y = y_top + constants.ROW_BASE_FIRST_LINE_OFFSET

        # 1. Date (Col 0)
        page.insert_text(
            pymupdf.Point(45.53, base_y),
            tx.date,
            fontname="F_REG",
            fontsize=7.5,
            color=constants.COLOR_BLACK
        )

        # 2. Sender / Receiver (Col 1)
        sender_font = "F_SBOLD" if tx.sender_font_style == "SemiBold" else ("F_BOLD" if tx.sender_font_style == "Bold" else "F_REG")
        sx = tx.sender_x if tx.sender_x is not None else 96.56
        # When 3 lines, sender y is slightly higher (11.00)
        sy = (y_top + 11.00) if len(tx.description_lines) >= 3 else base_y
        page.insert_text(
            pymupdf.Point(sx, sy),
            tx.sender_receiver_name,
            fontname=sender_font,
            fontsize=tx.sender_font_size,
            color=constants.COLOR_BLACK
        )
        if tx.sender_receiver_iban:
            iban_y = base_y + 10.03
            page.insert_text(
                pymupdf.Point(sx, iban_y),
                tx.sender_receiver_iban,
                fontname="F_REG",
                fontsize=tx.iban_font_size,
                color=constants.COLOR_BLACK
            )

        # 3. Description / Reference no (Col 2)
        desc_lines = tx.description_lines if tx.description_lines else [""]
        # If 3 or more lines, the original had a slightly tighter top offset (10.66) and 9.75 step
        if len(desc_lines) >= 3:
            desc_y = y_top + 10.66
            step = 9.75
        elif len(desc_lines) == 2:
            desc_y = base_y
            step = 9.00
        else:
            desc_y = base_y
            step = 9.75

        for line in desc_lines:
            page.insert_text(
                pymupdf.Point(239.44, desc_y),
                line,
                fontname="F_REG",
                fontsize=7.5,
                color=constants.COLOR_BLACK
            )
            desc_y += step

        # 4. Bank Reference No (Col 3) - Right aligned
        if tx.bank_reference_no:
            if tx.bank_ref_x is not None:
                bank_x = tx.bank_ref_x
            else:
                bank_w = self.font_reg.text_length(tx.bank_reference_no, 7.5)
                bank_x = constants.BANK_REF_RIGHT_EDGE - bank_w
            page.insert_text(
                pymupdf.Point(bank_x, base_y),
                tx.bank_reference_no,
                fontname="F_REG",
                fontsize=7.5,
                color=constants.COLOR_BLACK
            )

        # 5. Amount (Col 4) - Right aligned
        amt_str = format_currency_amount(tx.amount)
        amt_w = self.font_reg.text_length(amt_str, 7.5)
        amt_x = constants.AMOUNT_RIGHT_EDGE - amt_w
        page.insert_text(
            pymupdf.Point(amt_x, base_y),
            amt_str,
            fontname="F_REG",
            fontsize=7.5,
            color=constants.COLOR_BLACK
        )

        # Bottom dividing line
        line_color = constants.COLOR_BLACK if is_last_in_table else constants.COLOR_GRAY_LINE
        self._draw_horizontal_line(page, y_bottom, line_color, constants.LINE_THICKNESS)

        return y_bottom

    def _draw_opening_balance(self, page: pymupdf.Page, opening_balance: Decimal, y_top: float) -> float:
        """Draw Opening balance row right below the table header."""
        base_y = y_top + 11.44
        page.insert_text(
            pymupdf.Point(239.4404, base_y),
            "Opening balance",
            fontname="F_BOLD",
            fontsize=7.5,
            color=constants.COLOR_BLACK
        )
        bal_str = format_currency_amount(opening_balance)
        bal_w = self.font_bold.text_length(bal_str, 7.5)
        bal_x = constants.TURNOVER_RIGHT_EDGE - bal_w
        page.insert_text(
            pymupdf.Point(bal_x, base_y),
            bal_str,
            fontname="F_BOLD",
            fontsize=7.5,
            color=constants.COLOR_BLACK
        )
        y_bottom = y_top + constants.ROW_HEIGHT_TURNOVER
        self._draw_horizontal_line(page, y_bottom, constants.COLOR_BLACK, constants.LINE_THICKNESS)
        return y_bottom

    def _draw_turnovers(
        self,
        page: pymupdf.Page,
        debit_turnover: Decimal,
        credit_turnover: Decimal,
        y_top: float,
        closing_balance: Optional[Decimal] = None,
    ) -> float:
        """Draw Debit turnover, Credit turnover, and optional Closing balance rows."""
        # 1. Debit turnover row
        debit_base_y = y_top + 11.4395
        page.insert_text(
            pymupdf.Point(239.4404, debit_base_y),
            "Debit turnover",
            fontname="F_BOLD",
            fontsize=7.5,
            color=constants.COLOR_BLACK
        )
        debit_str = format_currency_amount(debit_turnover)
        debit_w = self.font_bold.text_length(debit_str, 7.5)
        debit_x = constants.TURNOVER_RIGHT_EDGE - debit_w
        page.insert_text(
            pymupdf.Point(debit_x, debit_base_y),
            debit_str,
            fontname="F_BOLD",
            fontsize=7.5,
            color=constants.COLOR_BLACK
        )
        debit_bottom_y = y_top + constants.ROW_HEIGHT_TURNOVER
        # Gray separator line
        self._draw_horizontal_line(page, debit_bottom_y, constants.COLOR_GRAY_LINE, constants.LINE_THICKNESS)

        # 2. Credit turnover row
        credit_base_y = debit_bottom_y + 11.44
        page.insert_text(
            pymupdf.Point(239.4404, credit_base_y),
            "Credit turnover",
            fontname="F_BOLD",
            fontsize=7.5,
            color=constants.COLOR_BLACK
        )
        credit_str = format_currency_amount(credit_turnover)
        credit_w = self.font_bold.text_length(credit_str, 7.5)
        credit_x = constants.TURNOVER_RIGHT_EDGE - credit_w
        page.insert_text(
            pymupdf.Point(credit_x, credit_base_y),
            credit_str,
            fontname="F_BOLD",
            fontsize=7.5,
            color=constants.COLOR_BLACK
        )
        credit_bottom_y = debit_bottom_y + constants.ROW_HEIGHT_TURNOVER

        if closing_balance is None:
            # Black final line
            self._draw_horizontal_line(page, credit_bottom_y, constants.COLOR_BLACK, 0.263)
            return credit_bottom_y

        # Gray separator line before Closing balance
        self._draw_horizontal_line(page, credit_bottom_y, constants.COLOR_GRAY_LINE, constants.LINE_THICKNESS)

        # 3. Closing balance row
        closing_base_y = credit_bottom_y + 11.44
        page.insert_text(
            pymupdf.Point(239.4404, closing_base_y),
            "Closing balance",
            fontname="F_BOLD",
            fontsize=7.5,
            color=constants.COLOR_BLACK
        )
        closing_str = format_currency_amount(closing_balance)
        closing_w = self.font_bold.text_length(closing_str, 7.5)
        closing_x = constants.TURNOVER_RIGHT_EDGE - closing_w
        page.insert_text(
            pymupdf.Point(closing_x, closing_base_y),
            closing_str,
            fontname="F_BOLD",
            fontsize=7.5,
            color=constants.COLOR_BLACK
        )
        closing_bottom_y = credit_bottom_y + constants.ROW_HEIGHT_TURNOVER
        # Black final line
        self._draw_horizontal_line(page, closing_bottom_y, constants.COLOR_BLACK, 0.263)
        return closing_bottom_y

    def _draw_footer(self, page: pymupdf.Page, page_num: int, total_pages: int):
        """Draw bottom guarantee notice, page number, bank contacts and links."""
        # Line 1: Guarantee text and page number
        page.insert_text(
            pymupdf.Point(constants.LEFT_MARGIN, constants.FOOTER_GUARANTEE_Y),
            "The funds on the accounts are guaranteed to the extent and with conditions stated in the Guarantee Fund Act and the information sheet.",
            fontname="F_REG",
            fontsize=constants.FOOTER_SIZE,
            color=constants.COLOR_BLACK
        )
        
        # Page number
        page_str = str(page_num)
        page.insert_text(
            pymupdf.Point(548.4382, constants.FOOTER_PAGE_NUM_Y),
            page_str,
            fontname="F_REG",
            fontsize=constants.FOOTER_SIZE,
            color=constants.COLOR_BLACK
        )

        # Line 2: Contacts
        by = constants.FOOTER_BOTTOM_Y
        page.insert_text(pymupdf.Point(42.5250, by), "AS LHV Pank", fontname="F_BOLD", fontsize=constants.FOOTER_SIZE, color=constants.COLOR_BLACK)
        page.insert_text(pymupdf.Point(100.6875, by), "Tartu mnt 2, 10145 Tallinn", fontname="F_REG", fontsize=constants.FOOTER_SIZE, color=constants.COLOR_BLACK)
        page.insert_text(pymupdf.Point(204.1500, by), "6 800 400", fontname="F_REG", fontsize=constants.FOOTER_SIZE, color=constants.COLOR_BLACK)
        page.insert_text(pymupdf.Point(249.4129, by), "info@lhv.ee", fontname="F_REG", fontsize=constants.FOOTER_SIZE, color=constants.COLOR_BLACK)
        page.insert_text(pymupdf.Point(301.9879, by), "lhv.ee", fontname="F_REG", fontsize=constants.FOOTER_SIZE, color=constants.COLOR_BLACK)

        # Underline under info@lhv.ee and lhv.ee
        shape = page.new_shape()
        uy = constants.FOOTER_UNDERLINE_Y
        # Under info@lhv.ee: 249.4129 -> 290.693
        shape.draw_line(pymupdf.Point(249.4129, uy), pymupdf.Point(290.6930, uy))
        # Under lhv.ee: 301.9879 -> 322.838
        shape.draw_line(pymupdf.Point(301.9879, uy), pymupdf.Point(322.8379, uy))
        shape.finish(color=constants.COLOR_BLACK, width=0.370)
        shape.commit()

        # Hyperlinks
        page.insert_link({
            'kind': pymupdf.LINK_URI,
            'from': pymupdf.Rect(249.412, 801.0, 290.738, 811.95),
            'uri': 'mailto:info@lhv.ee'
        })
        page.insert_link({
            'kind': pymupdf.LINK_URI,
            'from': pymupdf.Rect(301.988, 801.0, 322.875, 811.95),
            'uri': 'https://lhv.ee'
        })

    def _draw_horizontal_line(self, page: pymupdf.Page, y0: float, color, thickness: float):
        """Draw horizontal filled line matching exact vector geometry."""
        shape = page.new_shape()
        shape.draw_rect(pymupdf.Rect(constants.LEFT_MARGIN, y0, constants.RIGHT_MARGIN, y0 + thickness))
        shape.finish(fill=color, color=None, fill_opacity=1.0)
        shape.commit()
