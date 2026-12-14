"""Pixel-perfect PyMuPDF PDF renderer for Wise account statements."""

import os
from decimal import Decimal
from typing import Optional, List
import pymupdf

from .constants import (
    PAGE_WIDTH,
    PAGE_HEIGHT,
    COLOR_BLACK,
    COLOR_SUBDUED,
    COLOR_HEADER_TH,
    COLOR_DIVIDER_PRIMARY,
    COLOR_DIVIDER_SECONDARY,
    COLOR_DIVIDER_DARK,
    FONT_FAMILY,
    FONT_BOLD_BORDER_WIDTH,
    FONT_SIZE_TITLE,
    FONT_SIZE_PERIOD,
    FONT_SIZE_BALANCE_BAR,
    FONT_SIZE_ADDR_NAME,
    FONT_SIZE_ADDR_BODY,
    FONT_SIZE_GEN_DATE,
    FONT_SIZE_BOX_LABEL,
    FONT_SIZE_BOX_VALUE,
    FONT_SIZE_TH,
    FONT_SIZE_TX_DESC,
    FONT_SIZE_TX_SUB,
    FONT_SIZE_TX_AMT,
    FONT_SIZE_DISCLAIMER,
    FONT_SIZE_FOOTER_REF,
    FONT_SIZE_FOOTER_PAGE,
    P1_LOGO_X,
    P1_LOGO_Y,
    P1_COMPANY_NAME_Y,
    P1_COMPANY_ADDR_Y0,
    P1_COMPANY_ADDR_LINE_GAP,
    P1_TITLE_Y,
    P1_PERIOD_Y,
    P1_GENERATED_ON_Y,
    P1_BOX_TOP_Y,
    P1_BOX_BOTTOM_Y,
    P1_BOX_LINE_THICKNESS,
    P1_COL1_X,
    P1_COL2_X,
    P1_COL3_X,
    P1_BOX_LABEL1_Y,
    P1_BOX_LABEL1_HOLDER_Y,
    P1_BOX_VALUE1_Y,
    P1_BOX_HOLDER_VAL_Y0,
    P1_BOX_HOLDER_LINE_GAP,
    P1_BOX_LABEL2_Y,
    P1_BOX_VALUE2_Y,
    P1_BALANCE_BAR_LABEL_X,
    P1_BALANCE_BAR_Y,
    P1_BALANCE_BAR_LINE_Y,
    P1_BALANCE_BAR_LINE_THICKNESS,
    TH_Y,
    TH_X_DESC,
    TH_X_INCOMING,
    TH_X_OUTGOING,
    TH_X_BALANCE,
    RIGHT_INCOMING,
    RIGHT_OUTGOING,
    RIGHT_BALANCE,
    RIGHT_PAGE_NUM,
    FOOTER_REF_X,
    FOOTER_REF_Y,
    FOOTER_PAGE_Y,
    ROW_DESC_LINE2_OFFSET,
    SUBLINE_BAR_WIDTH,
    SUBLINE_BAR_HEIGHT,
    SUBLINE_BAR_TOP_OFFSET,
    SUBLINE_BAR_GAP,
)
from .logo import draw_wise_logo
from .models import Statement, StatementMetadata, Transaction
from .engine import format_amount, build_subline_items, calculate_running_balances
from .layout import layout_statement


DEFAULT_FONT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "assets",
    "fonts",
    "v3",
    "Inter-Regular.ttf"
)


class StatementRenderer:
    def __init__(self, font_path: Optional[str] = None):
        self.font_path = font_path or DEFAULT_FONT_PATH
        if not os.path.exists(self.font_path):
            raise FileNotFoundError(f"Inter font not found at: {self.font_path}")
        self.font = pymupdf.Font(fontfile=self.font_path)

    def render(self, statement: Statement) -> pymupdf.Document:
        meta = statement.metadata

        # Compute running balances and latest current balance if needed
        latest_balance = calculate_running_balances(
            statement.transactions,
            ending_balance=meta.current_balance
        )
        if meta.current_balance is None:
            meta.current_balance = latest_balance

        # Layout statement pages
        pages = layout_statement(statement.transactions, self.font)
        total_pages = len(pages)

        doc = pymupdf.open()

        for page_idx, page_layout in enumerate(pages):
            page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
            page.insert_font(fontname=FONT_FAMILY, fontfile=self.font_path)

            if page_layout.has_header:
                self._render_header(page, meta)

            self._render_rows(page, page_layout, is_last_page=(page_idx == total_pages - 1))

            if page_layout.has_disclaimer:
                self._render_disclaimer(page, meta, page_layout.disclaimer_y0)

            self._render_footer(page, meta, page_layout.page_number, total_pages)

        return doc

    def _render_header(self, page: pymupdf.Page, meta: StatementMetadata) -> None:
        # 1. Logo
        draw_wise_logo(page, P1_LOGO_X, P1_LOGO_Y)

        # 2. Company Info
        company = meta.company_info
        page.insert_text(
            pymupdf.Point(P1_LOGO_X, P1_COMPANY_NAME_Y),
            company.name,
            fontname=FONT_FAMILY,
            fontsize=FONT_SIZE_ADDR_NAME,
            render_mode=2,
            border_width=FONT_BOLD_BORDER_WIDTH,
            fill=COLOR_BLACK,
            color=COLOR_BLACK
        )
        for i, addr_line in enumerate(company.address_lines):
            page.insert_text(
                pymupdf.Point(P1_LOGO_X, P1_COMPANY_ADDR_Y0 + i * P1_COMPANY_ADDR_LINE_GAP),
                addr_line,
                fontname=FONT_FAMILY,
                fontsize=FONT_SIZE_ADDR_BODY,
                fill=COLOR_SUBDUED,
                color=COLOR_SUBDUED
            )

        # 3. Statement Title & Period
        title_text = f"{meta.currency} statement"
        page.insert_text(
            pymupdf.Point(P1_LOGO_X, P1_TITLE_Y),
            title_text,
            fontname=FONT_FAMILY,
            fontsize=FONT_SIZE_TITLE,
            render_mode=2,
            border_width=FONT_BOLD_BORDER_WIDTH,
            fill=COLOR_BLACK,
            color=COLOR_BLACK
        )

        period_text = f"{meta.period_start} [{meta.timezone}] - {meta.period_end} [{meta.timezone}]"
        page.insert_text(
            pymupdf.Point(P1_LOGO_X, P1_PERIOD_Y),
            period_text,
            fontname=FONT_FAMILY,
            fontsize=FONT_SIZE_PERIOD,
            render_mode=2,
            border_width=FONT_BOLD_BORDER_WIDTH,
            fill=COLOR_BLACK,
            color=COLOR_BLACK
        )

        gen_text = f"Generated on: {meta.generated_on}"
        page.insert_text(
            pymupdf.Point(P1_LOGO_X, P1_GENERATED_ON_Y),
            gen_text,
            fontname=FONT_FAMILY,
            fontsize=FONT_SIZE_GEN_DATE,
            fill=COLOR_SUBDUED,
            color=COLOR_SUBDUED
        )

        # 4. Account Details Box
        page.draw_rect(
            pymupdf.Rect(42.0, P1_BOX_TOP_Y, 553.275, P1_BOX_TOP_Y + P1_BOX_LINE_THICKNESS),
            fill=COLOR_DIVIDER_PRIMARY,
            color=None
        )
        page.draw_rect(
            pymupdf.Rect(42.0, P1_BOX_BOTTOM_Y, 553.275, P1_BOX_BOTTOM_Y + P1_BOX_LINE_THICKNESS),
            fill=COLOR_DIVIDER_PRIMARY,
            color=None
        )

        # Column 1: Account Holder
        holder = meta.account_holder
        page.insert_text(
            pymupdf.Point(P1_COL1_X, P1_BOX_LABEL1_HOLDER_Y),
            "Account Holder",
            fontname=FONT_FAMILY,
            fontsize=FONT_SIZE_BOX_LABEL,
            render_mode=2,
            border_width=FONT_BOLD_BORDER_WIDTH,
            fill=COLOR_BLACK,
            color=COLOR_BLACK
        )
        page.insert_text(
            pymupdf.Point(P1_COL1_X, P1_BOX_HOLDER_VAL_Y0),
            holder.name,
            fontname=FONT_FAMILY,
            fontsize=FONT_SIZE_ADDR_BODY,
            fill=COLOR_BLACK,
            color=COLOR_BLACK
        )
        for i, h_line in enumerate(holder.address_lines):
            page.insert_text(
                pymupdf.Point(P1_COL1_X, P1_BOX_HOLDER_VAL_Y0 + (i + 1) * P1_BOX_HOLDER_LINE_GAP),
                h_line,
                fontname=FONT_FAMILY,
                fontsize=FONT_SIZE_ADDR_BODY,
                fill=COLOR_BLACK,
                color=COLOR_BLACK
            )

        # Column 2 & Column 3: Dynamic account details
        details = meta.account_details

        # Resolve Column 2 items: up to 2 items [(label, value)]
        col2_items = []
        if details.extra_fields.get("col2_label1"):
            col2_items.append((details.extra_fields["col2_label1"], str(details.extra_fields.get("col2_val1", ""))))
            if details.extra_fields.get("col2_label2"):
                col2_items.append((details.extra_fields["col2_label2"], str(details.extra_fields.get("col2_val2", ""))))
        else:
            if details.account_number:
                col2_items.append(("Account number", str(details.account_number)))
            if details.iban:
                col2_items.append(("IBAN", str(details.iban)))

        # Resolve Column 3 items: up to 2 items [(label, value)]
        col3_items = []
        if details.extra_fields.get("col3_label1"):
            col3_items.append((details.extra_fields["col3_label1"], str(details.extra_fields.get("col3_val1", ""))))
            if details.extra_fields.get("col3_label2"):
                col3_items.append((details.extra_fields["col3_label2"], str(details.extra_fields.get("col3_val2", ""))))
        else:
            if details.sort_code:
                label_sc = details.extra_fields.get("sort_code_label", "UK sort code")
                col3_items.append((label_sc, str(details.sort_code)))
            if details.swift_bic:
                col3_items.append(("Swift/BIC", str(details.swift_bic)))

        # Render Column 2
        col2_label_ys = [P1_BOX_LABEL1_Y, P1_BOX_LABEL2_Y]
        col2_value_ys = [P1_BOX_VALUE1_Y, P1_BOX_VALUE2_Y]
        for idx, (label, val) in enumerate(col2_items[:2]):
            page.insert_text(
                pymupdf.Point(P1_COL2_X, col2_label_ys[idx]),
                label,
                fontname=FONT_FAMILY,
                fontsize=FONT_SIZE_BOX_LABEL,
                render_mode=2,
                border_width=FONT_BOLD_BORDER_WIDTH,
                fill=COLOR_BLACK,
                color=COLOR_BLACK
            )
            page.insert_text(
                pymupdf.Point(P1_COL2_X, col2_value_ys[idx]),
                val,
                fontname=FONT_FAMILY,
                fontsize=FONT_SIZE_BOX_VALUE,
                fill=COLOR_BLACK,
                color=COLOR_BLACK
            )

        # Render Column 3
        col3_label_ys = [P1_BOX_LABEL1_Y, P1_BOX_LABEL2_Y]
        col3_value_ys = [P1_BOX_VALUE1_Y, P1_BOX_VALUE2_Y]
        for idx, (label, val) in enumerate(col3_items[:2]):
            page.insert_text(
                pymupdf.Point(P1_COL3_X, col3_label_ys[idx]),
                label,
                fontname=FONT_FAMILY,
                fontsize=FONT_SIZE_BOX_LABEL,
                render_mode=2,
                border_width=FONT_BOLD_BORDER_WIDTH,
                fill=COLOR_BLACK,
                color=COLOR_BLACK
            )
            page.insert_text(
                pymupdf.Point(P1_COL3_X, col3_value_ys[idx]),
                val,
                fontname=FONT_FAMILY,
                fontsize=FONT_SIZE_BOX_VALUE,
                fill=COLOR_BLACK,
                color=COLOR_BLACK
            )

        # 5. Balance Bar
        bal_bar_label = f"{meta.currency} balance on {meta.period_end} [{meta.timezone}]"
        page.insert_text(
            pymupdf.Point(P1_BALANCE_BAR_LABEL_X, P1_BALANCE_BAR_Y),
            bal_bar_label,
            fontname=FONT_FAMILY,
            fontsize=FONT_SIZE_BALANCE_BAR,
            render_mode=2,
            border_width=FONT_BOLD_BORDER_WIDTH,
            fill=COLOR_BLACK,
            color=COLOR_BLACK
        )

        bal_bar_val = f"{format_amount(meta.current_balance)} {meta.currency}"
        bal_val_w = self.font.text_length(bal_bar_val, FONT_SIZE_BALANCE_BAR)
        # In original: origin is 500.44 for '0.44 GBP' (right edge 551.01 pt)
        page.insert_text(
            pymupdf.Point(551.01 - bal_val_w, P1_BALANCE_BAR_Y),
            bal_bar_val,
            fontname=FONT_FAMILY,
            fontsize=FONT_SIZE_BALANCE_BAR,
            render_mode=2,
            border_width=FONT_BOLD_BORDER_WIDTH,
            fill=COLOR_BLACK,
            color=COLOR_BLACK
        )

        # Dark divider below balance bar
        page.draw_rect(
            pymupdf.Rect(42.0, P1_BALANCE_BAR_LINE_Y, 553.275, P1_BALANCE_BAR_LINE_Y + P1_BALANCE_BAR_LINE_THICKNESS),
            fill=COLOR_DIVIDER_DARK,
            color=None
        )

        # 6. Table Headers
        headers = [
            ("Description", TH_X_DESC),
            ("Incoming", TH_X_INCOMING),
            ("Outgoing", TH_X_OUTGOING),
            ("Balance", TH_X_BALANCE)
        ]
        for th_text, th_x in headers:
            page.insert_text(
                pymupdf.Point(th_x, TH_Y),
                th_text,
                fontname=FONT_FAMILY,
                fontsize=FONT_SIZE_TH,
                render_mode=2,
                border_width=FONT_BOLD_BORDER_WIDTH,
                fill=COLOR_HEADER_TH,
                color=COLOR_HEADER_TH
            )

    def _render_rows(self, page: pymupdf.Page, page_layout, is_last_page: bool) -> None:
        total_rows = len(page_layout.rows)
        for r_idx, row in enumerate(page_layout.rows):
            is_doc_last_row = is_last_page and (r_idx == total_rows - 1)
            tx = row.tx

            # Description (Line 1 & optional Line 2)
            for l_idx, line in enumerate(row.desc_lines):
                line_y = row.y_desc + (l_idx * ROW_DESC_LINE2_OFFSET)
                page.insert_text(
                    pymupdf.Point(42.0, line_y),
                    line,
                    fontname=FONT_FAMILY,
                    fontsize=FONT_SIZE_TX_DESC,
                    fill=COLOR_BLACK,
                    color=COLOR_BLACK
                )

            # Subline
            sub_items = build_subline_items(tx)
            cur_x = 42.0
            for idx, item in enumerate(sub_items):
                page.insert_text(
                    pymupdf.Point(cur_x, row.y_sub),
                    item,
                    fontname=FONT_FAMILY,
                    fontsize=FONT_SIZE_TX_SUB,
                    fill=COLOR_SUBDUED,
                    color=COLOR_SUBDUED
                )
                cur_x += self.font.text_length(item, FONT_SIZE_TX_SUB)
                if idx < len(sub_items) - 1:
                    bar_x = cur_x + SUBLINE_BAR_GAP
                    page.draw_rect(
                        pymupdf.Rect(bar_x, row.y_sub - SUBLINE_BAR_TOP_OFFSET, bar_x + SUBLINE_BAR_WIDTH, row.y_sub - SUBLINE_BAR_TOP_OFFSET + SUBLINE_BAR_HEIGHT),
                        fill=COLOR_DIVIDER_SECONDARY,
                        color=None
                    )
                    cur_x = bar_x + SUBLINE_BAR_WIDTH + SUBLINE_BAR_GAP

            # Amounts Right Aligned
            if tx.incoming is not None:
                in_str = format_amount(tx.incoming)
                in_w = self.font.text_length(in_str, FONT_SIZE_TX_AMT)
                page.insert_text(
                    pymupdf.Point(RIGHT_INCOMING - in_w, row.y_amt),
                    in_str,
                    fontname=FONT_FAMILY,
                    fontsize=FONT_SIZE_TX_AMT,
                    fill=COLOR_BLACK,
                    color=COLOR_BLACK
                )

            if tx.outgoing is not None:
                out_str = format_amount(tx.outgoing, is_outgoing=True)
                out_w = self.font.text_length(out_str, FONT_SIZE_TX_AMT)
                page.insert_text(
                    pymupdf.Point(RIGHT_OUTGOING - out_w, row.y_amt),
                    out_str,
                    fontname=FONT_FAMILY,
                    fontsize=FONT_SIZE_TX_AMT,
                    fill=COLOR_BLACK,
                    color=COLOR_BLACK
                )

            if tx.balance is not None:
                bal_str = format_amount(tx.balance)
                bal_w = self.font.text_length(bal_str, FONT_SIZE_TX_AMT)
                page.insert_text(
                    pymupdf.Point(RIGHT_BALANCE - bal_w, row.y_amt),
                    bal_str,
                    fontname=FONT_FAMILY,
                    fontsize=FONT_SIZE_TX_AMT,
                    fill=COLOR_BLACK,
                    color=COLOR_BLACK
                )

            # Row bottom divider line (omit on very last row of document)
            if not is_doc_last_row:
                page.draw_rect(
                    pymupdf.Rect(42.0, row.y_line, 553.275, row.y_line + 0.75),
                    fill=COLOR_DIVIDER_SECONDARY,
                    color=None
                )

    def _render_disclaimer(self, page: pymupdf.Page, meta: StatementMetadata, y0: float) -> None:
        company = meta.company_info
        for i, line in enumerate(company.disclaimer_lines):
            page.insert_text(
                pymupdf.Point(44.25, y0 + i * 11.25),
                line,
                fontname=FONT_FAMILY,
                fontsize=FONT_SIZE_DISCLAIMER,
                fill=COLOR_SUBDUED,
                color=COLOR_SUBDUED
            )

        # "Need help? Visit wise.com/help"
        link_y = y0 + len(company.disclaimer_lines) * 11.25 + 6.75
        page.insert_text(
            pymupdf.Point(45.00, link_y),
            "Need help? Visit ",
            fontname=FONT_FAMILY,
            fontsize=FONT_SIZE_DISCLAIMER,
            fill=COLOR_SUBDUED,
            color=COLOR_SUBDUED
        )
        url_text = company.help_url
        url_x = 45.00 + self.font.text_length("Need help? Visit ", FONT_SIZE_DISCLAIMER)
        page.insert_text(
            pymupdf.Point(url_x, link_y),
            url_text,
            fontname=FONT_FAMILY,
            fontsize=FONT_SIZE_DISCLAIMER,
            render_mode=2,
            border_width=FONT_BOLD_BORDER_WIDTH,
            fill=COLOR_BLACK,
            color=COLOR_BLACK
        )
        # Underline
        url_w = self.font.text_length(url_text, FONT_SIZE_DISCLAIMER)
        page.draw_rect(
            pymupdf.Rect(url_x, link_y + 2.21, url_x + url_w, link_y + 2.585),
            fill=COLOR_BLACK,
            color=None
        )

    def _render_footer(self, page: pymupdf.Page, meta: StatementMetadata, page_num: int, total_pages: int) -> None:
        ref_text = f"ref:{meta.ref_id}"
        page.insert_text(
            pymupdf.Point(FOOTER_REF_X, FOOTER_REF_Y),
            ref_text,
            fontname=FONT_FAMILY,
            fontsize=FONT_SIZE_FOOTER_REF,
            fill=COLOR_SUBDUED,
            color=COLOR_SUBDUED
        )

        page_str = f"{page_num} / {total_pages}"
        page_w = self.font.text_length(page_str, FONT_SIZE_FOOTER_PAGE)
        page.insert_text(
            pymupdf.Point(RIGHT_PAGE_NUM - page_w, FOOTER_PAGE_Y),
            page_str,
            fontname=FONT_FAMILY,
            fontsize=FONT_SIZE_FOOTER_PAGE,
            fill=COLOR_BLACK,
            color=COLOR_BLACK
        )
