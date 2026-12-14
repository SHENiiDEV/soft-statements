#!/usr/bin/env python3
"""
Halifax Bank Statement PDF Generator
====================================
Generates pixel-perfect Halifax Bank Statements from JSON input matching the official Halifax template.
"""

import os
import sys
import json
import argparse
from typing import Dict, Any, List, Optional
from decimal import Decimal

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.pdfgen import canvas


# Exact Colors from Original PDF Sample
LINE_COLOR = colors.HexColor("#999999")         # Exact line color (0.6, 0.6, 0.6)
TEXT_DARK = colors.HexColor("#000000")          # Main text (0, 0, 0)
TEXT_MUTED = colors.HexColor("#000000")         # Secondary/legal text

# Locate Logo file
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
LOGO_CANDIDATES = [
    os.path.join(SCRIPT_DIR, "assets", "halifax_logo_clean.png"),
    os.path.join(SCRIPT_DIR, "assets", "halifax_logo.png"),
    os.path.join(SCRIPT_DIR, "halifax_logo.png"),
]


def get_logo_path() -> Optional[str]:
    for p in LOGO_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


def draw_halifax_logo(c: canvas.Canvas, x: float = 57.0, y: float = 786.5, width: float = 50.5, height: float = 32.5):
    """
    Draws the exact Halifax logo image matching bbox [57.0, 23.0, 107.5, 55.5] (RL: y=786.5).
    """
    logo_path = get_logo_path()
    if logo_path and os.path.exists(logo_path):
        c.drawImage(
            logo_path,
            x,
            y,
            width=width,
            height=height,
            mask="auto",
            preserveAspectRatio=True
        )
    else:
        c.setFillColor(colors.HexColor("#002855"))
        c.setFont("Helvetica-Bold", 18)
        c.drawString(x, y + 10, "HALIFAX")


def format_currency(val: Any) -> str:
    """Helper to format currency strings with commas."""
    if val is None or val == "":
        return ""
    if isinstance(val, (int, float, Decimal)):
        return f"{val:,.2f}"
    clean = str(val).replace("£", "").replace(",", "").strip()
    if not clean:
        return ""
    try:
        f = float(clean)
        return f"{f:,.2f}"
    except ValueError:
        return str(val)


class HalifaxStatementBuilder:
    def __init__(self, data: Dict[str, Any], output_path: str):
        self.data = self._process_and_validate_data(data)
        self.output_path = output_path
        self.page_width, self.page_height = A4  # 595.0, 842.0
        
        # Exact margins from original PDF
        self.margin_left = 57.0
        self.margin_right = 57.0
        self.right_edge = 538.0
        self.content_width = 481.0  # 538.0 - 57.0
        
        # Exact Column divider coordinates:
        # Date: 57.0 -> 115.66
        # Description: 115.66 -> 264.26
        # Type: 264.26 -> 303.37
        # Money In: 303.37 -> 381.58
        # Money Out: 381.58 -> 459.79
        # Balance: 459.79 -> 538.0
        self.col_divs = [115.66, 264.26, 303.37, 381.58, 459.79]
        
        # Exact Row and header heights from original PDF (25.0pt)
        self.header_height = 25.0
        self.row_height = 25.0
        
        # Page capacities: 17 rows on Page 1, 22 on intermediate pages, 18 on last page with legend
        self.p1_cap = 17
        self.pn_cap = 22
        self.p_last_cap = 18
        
        self.pages_transactions = self._paginate_transactions()
        self.total_pages = max(1, len(self.pages_transactions))

    def _process_and_validate_data(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        data = dict(raw_data)
        txs = data.get("transactions", [])
        
        total_in = Decimal("0.00")
        total_out = Decimal("0.00")
        
        for tx in txs:
            m_in_str = str(tx.get("money_in", "")).replace("£", "").replace(",", "").strip()
            m_out_str = str(tx.get("money_out", "")).replace("£", "").replace(",", "").strip()
            if m_in_str:
                try:
                    total_in += Decimal(m_in_str)
                except Exception:
                    pass
            if m_out_str:
                try:
                    total_out += Decimal(m_out_str)
                except Exception:
                    pass

        summary = data.get("summary", {})
        if not summary.get("money_in") and total_in > 0:
            summary["money_in"] = f"£{total_in:,.2f}"
        if not summary.get("money_out") and total_out > 0:
            summary["money_out"] = f"£{total_out:,.2f}"
            
        data["summary"] = summary
        return data

    def _paginate_transactions(self) -> List[List[Dict[str, Any]]]:
        all_tx = self.data.get("transactions", [])
        if not all_tx:
            return [[]]

        p1_cap = self.p1_cap        # 17
        pn_cap = self.pn_cap        # 22
        p_last_cap = self.p_last_cap # 18

        # If fits completely on Page 1 with legend (<= 12 rows)
        if len(all_tx) <= 12:
            return [all_tx]

        pages = []
        pages.append(all_tx[:p1_cap])
        remaining = all_tx[p1_cap:]

        while remaining:
            if len(remaining) <= p_last_cap:
                pages.append(remaining)
                break
            elif len(remaining) <= pn_cap:
                # If remaining is between 19 and 22 items, intermediate page takes the excess
                # and the final page gets exactly p_last_cap (18) with the legend
                current_take = len(remaining) - p_last_cap
                pages.append(remaining[:current_take])
                remaining = remaining[current_take:]
            else:
                pages.append(remaining[:pn_cap])
                remaining = remaining[pn_cap:]

        return pages

    def build_pdf(self):
        c = canvas.Canvas(self.output_path, pagesize=A4)
        c.setTitle("Halifax Statement")
        c.setAuthor("Halifax")
        c.setSubject("Bank Account Statement")

        for page_num, tx_slice in enumerate(self.pages_transactions, start=1):
            if page_num == 1:
                self._draw_page_1(c, tx_slice, page_num)
            else:
                self._draw_subsequent_page(c, tx_slice, page_num)
            
            c.showPage()

        c.save()

    def _draw_top_header(self, c: canvas.Canvas, page_num: int):
        # Exact Logo Image (bbox: [57.0, 23.0, 107.5, 55.5])
        draw_halifax_logo(c, x=57.0, y=786.5, width=50.5, height=32.5)

        # Statement Date (Center, baseline y=810.0)
        stmt_date = self.data.get("statement_date", "")
        c.setFont("Helvetica-Bold", 9.0)
        c.setFillColor(TEXT_DARK)
        c.drawCentredString(305.5, 810.0, stmt_date)

        # Page Number (Right, baseline y=810.0, right-aligned at 538.0)
        page_str = f"Page {page_num} of {self.total_pages}"
        c.setFont("Helvetica-Bold", 9.0)
        c.drawRightString(538.0, 810.0, page_str)

    def _draw_page_1(self, c: canvas.Canvas, transactions: List[Dict[str, Any]], page_num: int):
        self._draw_top_header(c, page_num)

        # Left Column: Document requested by
        c.setFont("Helvetica", 8.0)
        c.setFillColor(TEXT_DARK)
        c.drawString(57.0, 756.6, "Document requested by:")
        
        req = self.data.get("document_requested_by", {})
        name = req.get("name", "")
        addr_lines = req.get("address_lines", [])

        c.setFont("Helvetica", 9.0)
        c.drawString(57.0, 745.7, name)
        
        y_addr = 733.7
        for line in addr_lines:
            c.drawString(57.0, y_addr, line)
            y_addr -= 12.0

        # Right Column: Your Account (x=305.5)
        c.setFont("Helvetica", 12.0)
        c.setFillColor(TEXT_DARK)
        c.drawString(305.5, 756.9, "Your Account")

        acc = self.data.get("account_details", {})
        sort_code = acc.get("sort_code", "")
        account_num = acc.get("account_number", "")

        c.setFont("Helvetica-Bold", 9.0)
        c.drawString(305.5, 733.6, "Sort Code")
        c.setFont("Helvetica", 9.0)
        c.drawString(392.5, 733.6, sort_code)

        c.setFont("Helvetica-Bold", 9.0)
        c.drawString(305.5, 721.6, "Account Number")
        c.setFont("Helvetica", 9.0)
        c.drawString(392.5, 721.6, account_num)

        # Account Title & Date Range Bar (baseline y=669.9)
        acc_title = acc.get("account_title", "HALIFAX BASIC ACCT")
        c.setFont("Helvetica", 12.0)
        c.drawString(57.0, 669.9, acc_title)

        period = self.data.get("period", {})
        from_d = period.get("from_date", "")
        to_d = period.get("to_date", "")
        period_str = f"{from_d} to {to_d}" if from_d and to_d else ""
        c.drawRightString(538.0, 669.9, period_str)

        # Horizontal separator line under Account Title & Date Range (y=653.75)
        c.setStrokeColor(LINE_COLOR)
        c.setLineWidth(0.60)
        c.line(57.0, 653.75, 538.0, 653.75)

        # Summary Block (Money In/Out & Balances)
        summary = self.data.get("summary", {})
        
        # Row 1 (baseline y=629.4)
        c.setFont("Helvetica-Bold", 9.0)
        c.drawString(57.0, 629.4, "Money In")
        c.setFont("Helvetica", 9.0)
        c.drawRightString(291.0, 629.4, summary.get("money_in", ""))

        open_date = summary.get("opening_balance_date", from_d)
        close_date = summary.get("closing_balance_date", to_d)

        c.setFont("Helvetica-Bold", 9.0)
        c.drawString(304.0, 629.4, f"Balance on {open_date}")
        c.setFont("Helvetica", 9.0)
        c.drawRightString(538.0, 629.4, summary.get("opening_balance", ""))

        # Row 2 (baseline y=612.4)
        c.setFont("Helvetica-Bold", 9.0)
        c.drawString(57.0, 612.4, "Money Out")
        c.setFont("Helvetica", 9.0)
        c.drawRightString(291.0, 612.4, summary.get("money_out", ""))

        c.setFont("Helvetica-Bold", 9.0)
        c.drawString(304.0, 612.4, f"Balance on {close_date}")
        c.setFont("Helvetica", 9.0)
        c.drawRightString(538.0, 612.4, summary.get("closing_balance", ""))

        # Heading: Your Transactions (baseline y=574.6)
        c.setFont("Helvetica-Bold", 12.0)
        c.drawString(57.0, 574.6, "Your Transactions")

        # Draw Table (exact top line y=558.25)
        table_top_y = 558.25
        table_bottom_y = self._draw_transactions_table(c, transactions, table_top_y)

        # Continued note and Footer placed immediately after
        if self.total_pages > 1 and page_num < self.total_pages:
            c.setFont("Helvetica", 9.0)
            c.drawString(57.0, 87.0, "(Continued on next page)")
            self._draw_footer(c, start_y=73.5)
        elif self.total_pages == 1:
            self._draw_transaction_types_legend(c, top_y=197.3)
            self._draw_footer(c, start_y=73.5)

    def _draw_subsequent_page(self, c: canvas.Canvas, transactions: List[Dict[str, Any]], page_num: int):
        self._draw_top_header(c, page_num)

        # Sub-header (baseline y=756.4)
        acc = self.data.get("account_details", {})
        acc_title = acc.get("account_title", "HALIFAX BASIC ACCT")
        
        c.setFont("Helvetica", 12.0)
        c.setFillColor(TEXT_DARK)
        c.drawString(57.0, 756.4, acc_title)

        sort_code = acc.get("sort_code", "")
        account_num = acc.get("account_number", "")

        c.setFont("Helvetica-Bold", 9.0)
        c.drawString(305.5, 756.1, "Sort Code")
        c.setFont("Helvetica", 9.0)
        c.drawString(392.5, 756.1, sort_code)

        c.setFont("Helvetica-Bold", 9.0)
        c.drawString(305.5, 744.1, "Account Number")
        c.setFont("Helvetica", 9.0)
        c.drawString(392.5, 744.1, account_num)

        # Heading: Your Transactions (baseline y=720.8)
        c.setFont("Helvetica-Bold", 12.0)
        c.drawString(57.0, 720.8, "Your Transactions")

        # Table (top line y=704.5)
        table_top_y = 704.5
        table_bottom_y = self._draw_transactions_table(c, transactions, table_top_y)

        if page_num < self.total_pages:
            c.setFont("Helvetica", 9.0)
            c.drawString(57.0, 87.0, "(Continued on next page)")
            self._draw_footer(c, start_y=73.5)
        elif page_num == self.total_pages:
            self._draw_transaction_types_legend(c, top_y=197.3)
            self._draw_footer(c, start_y=73.5)

    def _draw_transactions_table(self, c: canvas.Canvas, transactions: List[Dict[str, Any]], top_y: float) -> float:
        """
        Renders the transaction table with flush left alignment for Date and exact column spacing.
        """
        header_height = self.header_height
        row_height = self.row_height
        num_rows = len(transactions)
        total_height = header_height + (num_rows * row_height)
        bottom_y = top_y - total_height

        x_date = 57.0
        x_desc = 115.66
        x_type = 264.26
        x_in = 303.37
        x_out = 381.58
        x_bal = 459.79
        x_end = 538.0

        # Grid styling
        c.setStrokeColor(LINE_COLOR)
        c.setLineWidth(0.60)

        # 1. Top horizontal line above header
        c.line(x_date, top_y, x_end, top_y)

        # 2. Bottom horizontal line under header
        c.line(x_date, top_y - header_height, x_end, top_y - header_height)

        # 3. Vertical column dividers spanning from top to bottom
        for x_div in [x_desc, x_type, x_in, x_out, x_bal]:
            c.line(x_div, top_y, x_div, bottom_y)

        # Header Titles (Helvetica-Bold 9.0pt, Date is flush with left edge)
        c.setFillColor(TEXT_DARK)
        c.setFont("Helvetica-Bold", 9.0)
        header_text_y = top_y - 16.7

        c.drawString(x_date, header_text_y, "Date")
        c.drawString(122.2, header_text_y, "Description")
        c.drawString(270.8, header_text_y, "Type")
        c.drawRightString(375.0, header_text_y, "Money In (£)")
        c.drawRightString(453.2, header_text_y, "Money Out (£)")
        c.drawRightString(531.4, header_text_y, "Balance (£)")

        # Transaction Rows (Helvetica Regular 9.0pt, Date is flush with left edge)
        c.setFont("Helvetica", 9.0)
        curr_top = top_y - header_height

        for tx in transactions:
            row_text_y = curr_top - 16.7
            
            # Date (flush with left margin)
            c.drawString(x_date, row_text_y, str(tx.get("date", "")))
            
            # Description (max 18 characters including spaces, hard truncated)
            desc = str(tx.get("description", ""))[:18]
            c.drawString(122.2, row_text_y, desc)
            
            # Type
            c.drawString(270.8, row_text_y, str(tx.get("type", "")))
            
            # Money In
            m_in = format_currency(tx.get("money_in", ""))
            if m_in:
                c.drawRightString(375.0, row_text_y, m_in)
                
            # Money Out
            m_out = format_currency(tx.get("money_out", ""))
            if m_out:
                c.drawRightString(453.2, row_text_y, m_out)
                
            # Balance
            bal = format_currency(tx.get("balance", ""))
            if bal:
                c.drawRightString(531.4, row_text_y, bal)

            curr_top -= row_height

        return bottom_y

    def _draw_transaction_types_legend(self, c: canvas.Canvas, top_y: float = 197.3) -> float:
        c.setFillColor(TEXT_DARK)
        c.setFont("Helvetica-Bold", 12.0)
        c.drawString(57.0, top_y, "Transaction types")

        # Separator line at y = 186.0
        c.setStrokeColor(LINE_COLOR)
        c.setLineWidth(0.60)
        c.line(57.0, 186.0, 538.0, 186.0)

        # 4 Columns legend data
        col1 = [
            ("BGC", "Bank Giro Credit"),
            ("COR", "Correction"),
            ("DEP", "Deposit"),
            ("MPI", "Mobile Payment In"),
            ("TFR", "Transfer"),
        ]
        col2 = [
            ("BP", "Bill Payments"),
            ("CPT", "Cashpoint"),
            ("FEE", "Fixed Service"),
            ("MPO", "Mobile Payment Out"),
        ]
        col3 = [
            ("CHG", "Charge"),
            ("DD", "Direct Debit"),
            ("FPI", "Faster Payment In"),
            ("PAY", "Payment"),
        ]
        col4 = [
            ("CHQ", "Cheque"),
            ("DEB", "Debit Card"),
            ("FPO", "Faster Payment Out"),
            ("SO", "Standing Order"),
        ]

        columns = [
            (59.0, 85.4, col1),
            (180.6, 207.0, col2),
            (302.1, 328.6, col3),
            (423.7, 450.1, col4)
        ]

        # 5 rows at baselines: 170.0, 154.0, 138.0, 122.0, 106.0
        y_baselines = [170.0, 154.0, 138.0, 122.0, 106.0]

        for code_x, desc_x, items in columns:
            for idx, (code, desc) in enumerate(items):
                y = y_baselines[idx]
                c.setFont("Helvetica-Bold", 8.5)
                c.drawString(code_x, y, code)
                c.setFont("Helvetica", 8.5)
                c.drawString(desc_x, y, desc)

        return 106.0

    def _draw_footer(self, c: canvas.Canvas, start_y: float = 73.5):
        """
        Draws the legal footer text starting at baseline `start_y`.
        """
        c.setFillColor(TEXT_MUTED)
        c.setFont("Helvetica", 6.8)

        # Line 1 (y = 73.5)
        c.drawString(57.0, 73.5, "If you think something is incorrect, please contact us on ")
        prefix_w = c.stringWidth("If you think something is incorrect, please contact us on ", "Helvetica", 6.8)
        c.setFont("Helvetica-Bold", 6.8)
        c.drawString(57.0 + prefix_w, 73.5, "0345 720 3040")

        # Line 2 (y = 61.1)
        c.setFont("Helvetica", 6.8)
        c.drawString(
            57.0, 61.1,
            "Halifax is a division of Bank of Scotland plc. Registered in Scotland No. SC327000. Registered Office: The Mound, Edinburgh EH1 1YZ."
        )

        # Line 3 (y = 53.7)
        c.drawString(
            57.0, 53.7,
            "Bank of Scotland plc is authorised by the Prudential Regulation Authority and regulated by the Financial Conduct Authority and the"
        )

        # Line 4 (y = 46.3)
        c.drawString(
            57.0, 46.3,
            "Prudential Regulation Authority under registration number 169628."
        )


def sanitize_pdf_metadata(pdf_path: str, statement_date_str: str = ""):
    """
    Sanitizes PDF metadata so it matches the official Halifax statement format:
    Producer: iText 2.1.5 (by lowagie.com)
    Format: PDF 1.4
    Removes ReportLab identifiers.
    """
    try:
        import fitz
        import datetime
        pdf_date = 'D:20260925143000Z'
        if statement_date_str:
            try:
                dt = datetime.datetime.strptime(statement_date_str.strip(), "%d %B %Y")
                pdf_date = dt.strftime("D:%Y%m%d143000Z")
            except Exception:
                pass
        doc = fitz.open(pdf_path)
        doc.set_metadata({
            'format': 'PDF 1.4',
            'title': '',
            'author': '',
            'subject': '',
            'keywords': '',
            'creator': '',
            'producer': 'iText 2.1.5 (by lowagie.com)',
            'creationDate': pdf_date,
            'modDate': pdf_date,
            'trapped': ''
        })
        # Save to temporary buffer then overwrite to ensure clean structure
        temp_path = pdf_path + ".tmp.pdf"
        doc.save(temp_path, incremental=False, deflate=True)
        doc.close()
        os.replace(temp_path, pdf_path)
    except Exception as e:
        print(f"Metadata sanitization warning: {e}", file=sys.stderr)


def generate_statement(data_or_path: Any, output_pdf_path: str, **kwargs) -> str:
    """
    Main API function to generate a Halifax statement PDF from JSON data or filepath.
    """
    if isinstance(data_or_path, str):
        with open(data_or_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    elif isinstance(data_or_path, dict):
        data = data_or_path
    else:
        raise ValueError("data_or_path must be a dictionary or a path to a JSON file")

    builder = HalifaxStatementBuilder(data, output_pdf_path)
    builder.build_pdf()
    sanitize_pdf_metadata(output_pdf_path, data.get("statement_date", ""))
    return output_pdf_path


def main():
    parser = argparse.ArgumentParser(description="Generate Halifax Bank Statement PDF from JSON")
    parser.add_argument("-i", "--input", default="sample_statement.json", help="Path to input JSON file")
    parser.add_argument("-o", "--output", default="statement.pdf", help="Path to output PDF file")
    args = parser.parse_args()

    if not os.path.exists(args.input):
        print(f"Error: Input JSON file '{args.input}' not found.")
        sys.exit(1)

    print(f"Generating statement from '{args.input}' -> '{args.output}'...")
    generate_statement(args.input, args.output)
    print(f"Statement generated successfully: {args.output}")


if __name__ == "__main__":
    main()

