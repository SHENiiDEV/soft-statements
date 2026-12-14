"""
Pixel-Perfect PDF Generator for ING Bank Romania Statements.
Constructs exact PDF content streams matching the iText 2.1.7 layout down to the point.
"""

import pymupdf
from typing import List, Dict, Any, Optional
from decimal import Decimal
import os
import sys

from constants import (
    PAGE_WIDTH,
    PAGE_HEIGHT,
    LEFT_MARGIN,
    RIGHT_MARGIN,
    COL_BOUNDS,
    COL1_TEXT_X,
    COL2_TEXT_X,
    COL3_TEXT_X,
    RIGHT_EDGE_SUMA,
    P1_TRANSACTIONS_TOP,
    P_CONT_TRANSACTIONS_TOP,
    P_CONT_FIRST_ROW_EXTRA_PAD,
    ROW_HEIGHT_BASE,
    LINE_STEP,
    FONT_INGME,
    FONT_HELVETICA_BOLD,
    FONT_HELVETICA
)
from engine import Transaction, FinancialEngine, LayoutEngine


def pdf_escape(text: Any) -> str:
    """Escapes special characters and normalizes Romanian diacritics to standard banking ASCII."""
    s = str(text)
    # Romanian diacritic normalization for standard banking WinAnsi / ASCII
    trans_map = {
        'ă': 'a', 'Ă': 'A',
        'â': 'a', 'Â': 'A',
        'î': 'i', 'Î': 'I',
        'ș': 's', 'Ș': 'S',
        'ş': 's', 'Ş': 'S',
        'ț': 't', 'Ț': 'T',
        'ţ': 't', 'Ţ': 'T',
    }
    for k, v in trans_map.items():
        s = s.replace(k, v)

    res = []
    for ch in s:
        if ch == '\\':
            res.append('\\\\')
        elif ch == '(':
            res.append('\\(')
        elif ch == ')':
            res.append('\\)')
        elif ord(ch) < 128:
            res.append(ch)
        else:
            # Fallback to nearest ASCII or omit if outside latin-1
            try:
                ch.encode('latin-1')
                res.append(ch)
            except UnicodeEncodeError:
                res.append('?')
    return "".join(res)


class StatementGenerator:
    def __init__(self, template_pdf_path: str = "samples/ing_statement_sample.pdf"):
        if not os.path.exists(template_pdf_path) and os.path.exists("assets/ing-resources.pdf"):
            template_pdf_path = "assets/ing-resources.pdf"
        if not os.path.exists(template_pdf_path):
            raise FileNotFoundError(f"Template PDF not found at {template_pdf_path}")
        self.template_doc = pymupdf.open(template_pdf_path)
        self.f_bold = pymupdf.Font("hebo")
        self.f_norm = pymupdf.Font("helv")

    def calc_suma_x(self, amount_str: str) -> float:
        """Calculates origin X for right-aligned amount in Helvetica-Bold 7.99 pt."""
        length = self.f_bold.text_length(amount_str, 7.99)
        return round(RIGHT_EDGE_SUMA - length, 2)

    def calc_summary_count_x(self, count_val: Any) -> float:
        """Calculates origin X for transaction count in Helvetica-Bold 7.99 pt."""
        length = self.f_bold.text_length(str(count_val), 7.99)
        return round(467.12 - length, 2)

    def calc_summary_sum_x(self, sum_val: str, is_bold: bool = False) -> float:
        """Calculates origin X for summary amounts."""
        font = self.f_bold if is_bold else self.f_norm
        length = font.text_length(sum_val, 7.99)
        return round(RIGHT_EDGE_SUMA - length, 2)

    def _build_header_graphics(self) -> str:
        """Top dividing line, orange brackets around 'Extras de cont', and ING logo."""
        return r"""q
0.0375 w
2 J
0 j
10 M
[]0 d
0.6 0.6 0.6 rg
566.92 756.86 m
28.35 756.86 l
28.35 756.97 l
566.92 756.97 l
h
f
1 0.4 0 rg
475.85 808.34 m
476.93 809.43 478.41 810.03 479.95 810 c
482.29 810 l
482.29 807.6 l
479.85 807.6 l
478.96 807.6 478.12 807.24 477.5 806.6 c
h
f
482.29 771.9 m
479.85 771.9 l
478.31 771.9 476.84 772.52 475.78 773.63 c
477.54 775.26 l
478.17 774.63 479.02 774.29 479.91 774.3 c
482.29 774.3 l
h
f
475.85 773.56 m
474.76 774.64 474.16 776.13 474.19 777.66 c
474.19 804.34 l
474.19 805.87 474.81 807.34 475.92 808.41 c
477.54 806.64 l
476.92 806.02 476.57 805.17 476.59 804.28 c
476.59 777.56 l
476.59 776.68 476.95 775.83 477.58 775.22 c
h
f
0.3451 0.3451 0.35686 rg
BT
/F1 12 Tf
1 0 0 1 482.29 771.9 Tm
( )Tj
ET
BT
/F1 12 Tf
1 0 0 1 558.83 771.9 Tm
( )Tj
ET
0.53333 0.53333 0.53333 rg
BT
/F1 12 Tf
1 0 0 1 482.29 788.21 Tm
(Extras de cont)Tj
ET
1 0.4 0 rg
558.83 810 m
561.26 810 l
562.8 810 564.27 809.38 565.34 808.27 c
563.57 806.64 l
562.94 807.27 562.09 807.61 561.21 807.6 c
558.83 807.6 l
h
f
565.27 773.56 m
564.18 772.47 562.7 771.87 561.16 771.9 c
558.83 771.9 l
558.83 774.3 l
561.26 774.3 l
562.15 774.3 562.99 774.66 563.61 775.3 c
h
f
565.27 808.34 m
566.35 807.26 566.95 805.77 566.92 804.24 c
566.92 777.56 l
566.92 776.03 566.3 774.56 565.2 773.49 c
563.57 775.26 l
564.2 775.88 564.54 776.73 564.52 777.62 c
564.53 804.34 l
564.53 805.22 564.17 806.07 563.53 806.68 c
h
f
q 116.21 0 0 28.91 28.35 781.09 cm /img1 Do Q
0.3451 0.3451 0.35686 rg
BT
/F1 7.01 Tf
1 0 0 1 162.15 802.99 Tm
(ING Bank N.V. Amsterdam Sucursala Bucuresti,)Tj
ET
BT
/F1 7.01 Tf
1 0 0 1 162.15 794.59 Tm
(Str. Aviator Popisteanu, nr. 54A, Cladirea nr. 3, sector 1, 012095 Bucuresti, Romania)Tj
ET
BT
/F1 7.01 Tf
1 0 0 1 162.15 786.19 Tm
(RC: J40/16100/1994, CIF: RO6151100, RIC: RB-PJS-40-024/18.02.1999)Tj
ET
BT
/F1 7.01 Tf
1 0 0 1 162.15 777.79 Tm
(Tel: +40 21 222 16 00, Fax: +40 21 222 14 01, www.ing.ro)Tj
ET
BT
/F1 7.01 Tf
1 0 0 1 162.15 769.39 Tm
(BIC code \(SWIFT\): INGBROBU)Tj
ET"""

    def _build_footer(self, page_num: int, total_pages: int) -> str:
        """Page number and electronic statement disclaimer."""
        page_str = str(page_num)
        total_str = str(total_pages)
        # Position of current page number
        if len(page_str) == 1:
            curr_x = 549.26
        elif len(page_str) == 2:
            curr_x = 545.33
        else:
            curr_x = 541.40

        return f"""BT
/F1 7.01 Tf
1 0 0 1 553.24 34.01 Tm
( )Tj
ET
BT
/F1 7.01 Tf
1 0 0 1 557.25 34.01 Tm
( )Tj
ET
BT
/F1 7.01 Tf
1 0 0 1 {curr_x:.2f} 34.01 Tm
({page_str})Tj
ET
BT
/F1 7.01 Tf
1 0 0 1 555 34.01 Tm
(\\\\)Tj
ET
BT
/F1 7.01 Tf
1 0 0 1 559.01 34.01 Tm
({total_str})Tj
ET
BT
/F1 7.01 Tf
1 0 0 1 28.35 43.5 Tm
(Acest document a fost emis printr-un instrument de plata electronica. Informatii despre schema de garantare a depozitelor si tipurile de conturi eligibile sunt disponibile pe )Tj
ET
BT
/F1 7.01 Tf
1 0 0 1 28.35 34.01 Tm
(www.ing.ro/dgs si in locatiile bancii.)Tj
ET"""

    def _build_row_divider(self, line_bottom_y: float) -> str:
        """Emits the 4 horizontal segment lines for a row dividing border."""
        # Convert top-down Y to bottom-up PDF Y
        y_pdf = round(PAGE_HEIGHT - line_bottom_y, 2)
        y_top_pdf = round(y_pdf + 0.11, 2)
        return f"""109.16 {y_pdf:.2f} m
28.35 {y_pdf:.2f} l
28.35 {y_top_pdf:.2f} l
109.16 {y_top_pdf:.2f} l
h
f
308.44 {y_pdf:.2f} m
109.16 {y_pdf:.2f} l
109.16 {y_top_pdf:.2f} l
308.44 {y_top_pdf:.2f} l
h
f
469.99 {y_pdf:.2f} m
308.44 {y_pdf:.2f} l
308.44 {y_top_pdf:.2f} l
469.99 {y_top_pdf:.2f} l
h
f
566.92 {y_pdf:.2f} m
469.99 {y_pdf:.2f} l
469.99 {y_top_pdf:.2f} l
566.92 {y_top_pdf:.2f} l
h
f"""

    def build_page_1_stream(
        self,
        account_info: Dict[str, Any],
        summary: Dict[str, Any],
        transactions: List[Transaction],
        page_num: int,
        total_pages: int
    ) -> str:
        parts = ["q\nBT\n0 841.88 Td\nET\nQ"]
        parts.append(self._build_header_graphics())
        parts.append(self._build_footer(page_num, total_pages))

        # Page clipping and Account Info / Summary table background & borders
        parts.append("""28.35 754.01 m
566.92 754.01 l
566.92 51.07 l
28.35 51.07 l
28.35 754.01 l
h
W
n
Q
q
28.35 677.03 m
28.35 654.34 l
566.92 654.34 l
566.92 677.03 l
h
W
n
0.92941 0.92941 0.92941 rg
28.35 677.03 m
28.35 654.34 l
566.92 654.34 l
566.92 677.03 l
h
f
Q
q
28.35 754.01 m
28.35 51.07 l
566.92 51.07 l
566.92 754.01 l
h
W
n
0.6 0.6 0.6 rg
28.35 619.01 m
308.44 619.01 l
308.44 618.9 l
28.35 618.9 l
h
f
308.44 619.01 m
469.99 619.01 l
469.99 618.9 l
308.44 618.9 l
h
f
469.99 619.01 m
566.92 619.01 l
566.92 618.9 l
469.99 618.9 l
h
f
Q
q
28.35 553.91 m
28.35 531.22 l
566.92 531.22 l
566.92 553.91 l
h
W
n
0.92941 0.92941 0.92941 rg
28.35 553.91 m
28.35 531.22 l
566.92 531.22 l
566.92 553.91 l
h
f
Q
q
28.35 754.01 m
28.35 51.07 l
566.92 51.07 l
566.92 754.01 l
h
W
n
0.6 0.6 0.6 rg
28.35 495.9 m
109.16 495.9 l
109.16 495.79 l
28.35 495.79 l
h
f""")

        # Dividing lines for Page 1 transactions
        # First transaction starts at top-down y = 345.98
        curr_y = P1_TRANSACTIONS_TOP
        row_layouts = []
        for t in transactions:
            h = t.calc_height(is_first_on_continuation=False)
            line_bottom = curr_y + h
            parts.append(self._build_row_divider(line_bottom))
            row_layouts.append((curr_y, line_bottom, t))
            curr_y = line_bottom

        # Account Details text
        parts.append(f"""0.3451 0.3451 0.35686 rg
BT
/F1 7.99 Tf
1 0 0 1 34.01 739.16 Tm
(Numar extras cont:)Tj
ET
BT
/F2 7.99 Tf
1 0 0 1 114.83 739.42 Tm
({pdf_escape(account_info.get('numar_extras', '10'))})Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 314.1 739.16 Tm
(Titular cont:)Tj
ET
BT
/F2 7.99 Tf
1 0 0 1 394.88 739.42 Tm
({pdf_escape(account_info.get('titular_cont', ''))})Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 34.01 727.16 Tm
(Data extras cont:)Tj
ET
BT
/F2 7.99 Tf
1 0 0 1 114.83 727.42 Tm
({pdf_escape(account_info.get('data_extras', ''))})Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 314.1 727.16 Tm
({pdf_escape(account_info.get('id_label', 'CNP:' if 'cnp' in account_info else 'CUI:'))})Tj
ET
BT
/F2 7.99 Tf
1 0 0 1 394.88 727.42 Tm
({pdf_escape(account_info.get('cnp') or account_info.get('cui', ''))})Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 34.01 715.16 Tm
(Numar cont:)Tj
ET
BT
/F2 7.99 Tf
1 0 0 1 114.83 715.42 Tm
({pdf_escape(account_info.get('numar_cont', ''))})Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 314.1 715.16 Tm
(Adresa:)Tj
ET
BT
/F2 7.99 Tf
1 0 0 1 394.88 715.42 Tm
({pdf_escape(account_info.get('adresa_line1', ''))})Tj
ET
BT
/F2 7.99 Tf
1 0 0 1 394.88 703.42 Tm
({pdf_escape(account_info.get('adresa_line2', ''))})Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 34.01 703.16 Tm
(Valuta:)Tj
ET
BT
/F2 7.99 Tf
1 0 0 1 114.83 703.42 Tm
({pdf_escape(account_info.get('valuta', 'RON'))})Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 34.01 691.16 Tm
(Nume cont:)Tj
ET
BT
/F2 7.99 Tf
1 0 0 1 114.83 691.42 Tm
({pdf_escape(account_info.get('nume_cont', 'Cont curent'))})Tj
ET""")

        # Rezumat section
        sold_init_x = self.calc_summary_sum_x(summary['sold_initial'], is_bold=True)
        cred_cnt_x = self.calc_summary_count_x(summary['total_creditari_count'])
        cred_sum_x = self.calc_summary_sum_x(summary['total_creditari_sum'], is_bold=False)
        deb_cnt_x = self.calc_summary_count_x(summary['total_debitari_count'])
        deb_sum_x = self.calc_summary_sum_x(summary['total_debitari_sum'], is_bold=False)
        sold_fin_x = self.calc_summary_sum_x(summary['sold_final'], is_bold=True)

        parts.append(f"""BT
/F1 9 Tf
1 0 0 1 34.01 662.1 Tm
(Rezumat)Tj
ET
1 0.4 0 rg
BT
/F1 7.99 Tf
1 0 0 1 34.01 639.49 Tm
(Data)Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 440.25 639.49 Tm
(Numar )Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 433.69 627.49 Tm
(tranzactii)Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 543.49 639.49 Tm
(Suma)Tj
ET
0.3451 0.3451 0.35686 rg
BT
/F3 7.99 Tf
1 0 0 1 34.01 604.42 Tm
({pdf_escape(summary.get('data_start', ''))})Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 314.1 604.05 Tm
(Sold initial:)Tj
ET
BT
/F2 7.99 Tf
1 0 0 1 {sold_init_x:.2f} 604.31 Tm
({pdf_escape(summary['sold_initial'])})Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 314.1 592.05 Tm
(Total creditari:)Tj
ET
BT
/F2 7.99 Tf
1 0 0 1 {cred_cnt_x:.2f} 592.31 Tm
({summary['total_creditari_count']})Tj
ET
BT
/F3 7.99 Tf
1 0 0 1 {cred_sum_x:.2f} 592.42 Tm
({pdf_escape(summary['total_creditari_sum'])})Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 314.1 580.05 Tm
(Total debitari:)Tj
ET
BT
/F2 7.99 Tf
1 0 0 1 {deb_cnt_x:.2f} 580.31 Tm
({summary['total_debitari_count']})Tj
ET
BT
/F3 7.99 Tf
1 0 0 1 {deb_sum_x:.2f} 580.42 Tm
({pdf_escape(summary['total_debitari_sum'])})Tj
ET
BT
/F3 7.99 Tf
1 0 0 1 34.01 568.42 Tm
({pdf_escape(summary.get('data_end', ''))})Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 314.1 568.05 Tm
(Sold final:)Tj
ET
BT
/F2 7.99 Tf
1 0 0 1 {sold_fin_x:.2f} 568.31 Tm
({pdf_escape(summary['sold_final'])})Tj
ET""")

        # Tranzactii header
        parts.append("""BT
/F1 9 Tf
1 0 0 1 34.01 538.99 Tm
(Tranzactii)Tj
ET
1 0.4 0 rg
BT
/F1 7.99 Tf
1 0 0 1 34.01 516.38 Tm
(Data procesarii)Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 114.83 516.38 Tm
(Beneficiar / Ordonator)Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 314.1 516.38 Tm
(Tip tranzactie)Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 543.49 516.38 Tm
(Suma)Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 34.01 504.38 Tm
(Referinta bancii)Tj
ET
BT
/F1 7.99 Tf
1 0 0 1 314.1 504.38 Tm
(Detalii)Tj
ET
0.3451 0.3451 0.35686 rg""")

        # Transactions text rows
        for line_top, line_bottom, t in row_layouts:
            y1_topdown = line_top + 14.59
            y1_pdf = round(PAGE_HEIGHT - y1_topdown, 2)
            y1_bold_pdf = round(PAGE_HEIGHT - (y1_topdown + 0.11), 2)

            # Col 1: Date & Reference
            if t.date:
                parts.append(f"BT\n/F3 7.99 Tf\n1 0 0 1 34.01 {y1_pdf:.2f} Tm\n({pdf_escape(t.date)})Tj\nET")
            if t.reference:
                parts.append(f"BT\n/F3 7.99 Tf\n1 0 0 1 34.01 {y1_pdf - LINE_STEP:.2f} Tm\n({pdf_escape(t.reference)})Tj\nET")

            # Col 2: Beneficiary lines (first line bold, subsequent regular)
            for idx, b_line in enumerate(t.beneficiary_lines):
                font = "/F2" if idx == 0 else "/F3"
                y_baseline = y1_bold_pdf if idx == 0 else (y1_pdf - idx * LINE_STEP)
                parts.append(f"BT\n{font} 7.99 Tf\n1 0 0 1 114.83 {y_baseline:.2f} Tm\n({pdf_escape(b_line)})Tj\nET")

            # Col 3: Details lines
            for idx, d_line in enumerate(t.details_lines):
                y_baseline = y1_pdf - idx * LINE_STEP
                parts.append(f"BT\n/F3 7.99 Tf\n1 0 0 1 314.1 {y_baseline:.2f} Tm\n({pdf_escape(d_line)})Tj\nET")

            # Col 4: Suma (right aligned)
            amt_str = t.format_amount()
            suma_x = self.calc_suma_x(amt_str)
            parts.append(f"BT\n/F2 7.99 Tf\n1 0 0 1 {suma_x:.2f} {y1_bold_pdf:.2f} Tm\n({pdf_escape(amt_str)})Tj\nET")

        return "\n".join(parts)

    def build_continuation_page_stream(
        self,
        transactions: List[Transaction],
        page_num: int,
        total_pages: int
    ) -> str:
        parts = ["q\nBT\n0 841.88 Td\nET\nQ"]
        parts.append(self._build_header_graphics())
        parts.append(self._build_footer(page_num, total_pages))

        parts.append("""28.35 754.01 m
566.92 754.01 l
566.92 51.07 l
28.35 51.07 l
28.35 754.01 l
h
W
n
0.6 0.6 0.6 rg""")

        # Transactions divider lines
        curr_y = P_CONT_TRANSACTIONS_TOP
        row_layouts = []
        for idx, t in enumerate(transactions):
            is_first = (idx == 0)
            h = t.calc_height(is_first_on_continuation=is_first)
            line_bottom = curr_y + h
            parts.append(self._build_row_divider(line_bottom))
            row_layouts.append((curr_y, line_bottom, t, is_first))
            curr_y = line_bottom

        parts.append("0.3451 0.3451 0.35686 rg")

        # Transactions text
        for line_top, line_bottom, t, is_first in row_layouts:
            extra_pad = P_CONT_FIRST_ROW_EXTRA_PAD if is_first else 0.0
            y1_topdown = line_top + 14.59 + extra_pad
            y1_pdf = round(PAGE_HEIGHT - y1_topdown, 2)
            y1_bold_pdf = round(PAGE_HEIGHT - (y1_topdown + 0.11), 2)

            # Col 1: Date & Reference
            if t.date:
                parts.append(f"BT\n/F3 7.99 Tf\n1 0 0 1 34.01 {y1_pdf:.2f} Tm\n({pdf_escape(t.date)})Tj\nET")
            if t.reference:
                parts.append(f"BT\n/F3 7.99 Tf\n1 0 0 1 34.01 {y1_pdf - LINE_STEP:.2f} Tm\n({pdf_escape(t.reference)})Tj\nET")

            # Col 2: Beneficiary lines
            for idx, b_line in enumerate(t.beneficiary_lines):
                font = "/F2" if idx == 0 else "/F3"
                y_baseline = y1_bold_pdf if idx == 0 else (y1_pdf - idx * LINE_STEP)
                parts.append(f"BT\n{font} 7.99 Tf\n1 0 0 1 114.83 {y_baseline:.2f} Tm\n({pdf_escape(b_line)})Tj\nET")

            # Col 3: Details lines
            for idx, d_line in enumerate(t.details_lines):
                y_baseline = y1_pdf - idx * LINE_STEP
                parts.append(f"BT\n/F3 7.99 Tf\n1 0 0 1 314.1 {y_baseline:.2f} Tm\n({pdf_escape(d_line)})Tj\nET")

            # Col 4: Suma
            amt_str = t.format_amount()
            suma_x = self.calc_suma_x(amt_str)
            parts.append(f"BT\n/F2 7.99 Tf\n1 0 0 1 {suma_x:.2f} {y1_bold_pdf:.2f} Tm\n({pdf_escape(amt_str)})Tj\nET")

        return "\n".join(parts)

    def build_last_page_stream(
        self,
        transactions: List[Transaction],
        page_num: int,
        total_pages: int
    ) -> str:
        parts = ["q\nBT\n0 841.88 Td\nET\nQ"]
        parts.append(self._build_header_graphics())
        parts.append(self._build_footer(page_num, total_pages))

        parts.append("""28.35 754.01 m
566.92 754.01 l
566.92 51.07 l
28.35 51.07 l
28.35 754.01 l
h
W
n
0.6 0.6 0.6 rg""")

        curr_y = P_CONT_TRANSACTIONS_TOP
        row_layouts = []
        for idx, t in enumerate(transactions):
            is_first = (idx == 0)
            h = t.calc_height(is_first_on_continuation=is_first)
            line_bottom = curr_y + h
            parts.append(self._build_row_divider(line_bottom))
            row_layouts.append((curr_y, line_bottom, t, is_first))
            curr_y = line_bottom

        # End of statement line divider
        # In sample, line at y=286.02 (bottom-up: 555.75)
        # Delta from last tx divider (254.07) to end line (286.02) is 31.95 pt
        end_text_y_topdown = curr_y + 17.43
        end_line_y_topdown = curr_y + 31.95
        end_line_pdf = round(PAGE_HEIGHT - end_line_y_topdown, 2)
        end_line_top_pdf = round(end_line_pdf + 0.11, 2)

        parts.append(f"""566.92 {end_line_pdf:.2f} m
28.35 {end_line_pdf:.2f} l
28.35 {end_line_top_pdf:.2f} l
566.92 {end_line_top_pdf:.2f} l
h
f""")

        parts.append("0.3451 0.3451 0.35686 rg")

        # Transactions text
        for line_top, line_bottom, t, is_first in row_layouts:
            extra_pad = P_CONT_FIRST_ROW_EXTRA_PAD if is_first else 0.0
            y1_topdown = line_top + 14.59 + extra_pad
            y1_pdf = round(PAGE_HEIGHT - y1_topdown, 2)
            y1_bold_pdf = round(PAGE_HEIGHT - (y1_topdown + 0.11), 2)

            if t.date:
                parts.append(f"BT\n/F3 7.99 Tf\n1 0 0 1 34.01 {y1_pdf:.2f} Tm\n({pdf_escape(t.date)})Tj\nET")
            if t.reference:
                parts.append(f"BT\n/F3 7.99 Tf\n1 0 0 1 34.01 {y1_pdf - LINE_STEP:.2f} Tm\n({pdf_escape(t.reference)})Tj\nET")

            for idx, b_line in enumerate(t.beneficiary_lines):
                font = "/F2" if idx == 0 else "/F3"
                y_baseline = y1_bold_pdf if idx == 0 else (y1_pdf - idx * LINE_STEP)
                parts.append(f"BT\n{font} 7.99 Tf\n1 0 0 1 114.83 {y_baseline:.2f} Tm\n({pdf_escape(b_line)})Tj\nET")

            for idx, d_line in enumerate(t.details_lines):
                y_baseline = y1_pdf - idx * LINE_STEP
                parts.append(f"BT\n/F3 7.99 Tf\n1 0 0 1 314.1 {y_baseline:.2f} Tm\n({pdf_escape(d_line)})Tj\nET")

            amt_str = t.format_amount()
            suma_x = self.calc_suma_x(amt_str)
            parts.append(f"BT\n/F2 7.99 Tf\n1 0 0 1 {suma_x:.2f} {y1_bold_pdf:.2f} Tm\n({pdf_escape(amt_str)})Tj\nET")

        # SFARSIT EXTRAS DE CONT and Signatures block
        end_text_pdf = round(PAGE_HEIGHT - end_text_y_topdown, 2)
        sig_name_y = end_line_y_topdown + 14.92
        sig_sub1_y = sig_name_y + 12.00
        sig_sub2_y = sig_sub1_y + 12.00

        sig_name_pdf = round(PAGE_HEIGHT - sig_name_y, 2)
        sig_sub1_pdf = round(PAGE_HEIGHT - sig_sub1_y, 2)
        sig_sub2_pdf = round(PAGE_HEIGHT - sig_sub2_y, 2)

        # Images positions
        img_sig_y_topdown = end_line_y_topdown + 42.11
        img_sig_pdf = round(PAGE_HEIGHT - (img_sig_y_topdown + 99.23), 2)
        img_lion_y_topdown = end_line_y_topdown + 5.77
        img_lion_pdf = round(PAGE_HEIGHT - (img_lion_y_topdown + 56.70), 2)

        parts.append(f"""BT
/F3 7.99 Tf
1 0 0 1 246 {end_text_pdf:.2f} Tm
(SFARSIT EXTRAS DE CONT)Tj
ET
BT
/F3 9 Tf
1 0 0 1 80.36 {sig_name_pdf:.2f} Tm
(CODIN NEGOVAN)Tj
ET
0.50588 0.5098 0.55294 rg
BT
/F3 7.99 Tf
1 0 0 1 84.45 {sig_sub1_pdf:.2f} Tm
(Director Dezvoltare)Tj
ET
BT
/F3 7.99 Tf
1 0 0 1 94.88 {sig_sub2_pdf:.2f} Tm
(Produse IMM)Tj
ET
q 99.23 0 0 99.23 69 {img_sig_pdf:.2f} cm /img2 Do Q
q 104.89 0 0 56.7 246.64 {img_lion_pdf:.2f} cm /img4 Do Q
0.3451 0.3451 0.35686 rg
BT
/F3 9 Tf
1 0 0 1 440.96 {sig_name_pdf:.2f} Tm
(LUANA SORESCU)Tj
ET
0.50588 0.5098 0.55294 rg
BT
/F3 7.99 Tf
1 0 0 1 441.3 {sig_sub1_pdf:.2f} Tm
(Director Departament)Tj
ET
BT
/F3 7.99 Tf
1 0 0 1 437.29 {sig_sub2_pdf:.2f} Tm
(Societati Romane Medii)Tj
ET
q 99.23 0 0 99.23 429.86 {img_sig_pdf:.2f} cm /img5 Do Q
Q
q
Q""")

        return "\n".join(parts)

    def generate(
        self,
        account_info: Dict[str, Any],
        summary: Dict[str, Any],
        transactions: List[Transaction],
        output_pdf_path: str
    ) -> str:
        """Generates the full multi-page PDF."""
        pages_txs = LayoutEngine.paginate(transactions)
        total_pages = len(pages_txs)

        out_doc = pymupdf.open()

        for p_idx, page_txs in enumerate(pages_txs):
            is_page_1 = (p_idx == 0)
            is_last = (p_idx == total_pages - 1)

            # Choose template page with required resources:
            # Last page template (index 22 in sample) has all image XObjects (/img1, /img2, /img4, /img5)
            # Page 0 has /img1
            template_pno = 22 if is_last else 0
            out_doc.insert_pdf(self.template_doc, from_page=template_pno, to_page=template_pno)
            page = out_doc[p_idx]
            c_xref = page.get_contents()[0]

            if is_page_1:
                stream_content = self.build_page_1_stream(
                    account_info, summary, page_txs, p_idx + 1, total_pages
                )
            elif is_last:
                stream_content = self.build_last_page_stream(
                    page_txs, p_idx + 1, total_pages
                )
            else:
                stream_content = self.build_continuation_page_stream(
                    page_txs, p_idx + 1, total_pages
                )

            out_doc.update_stream(c_xref, stream_content.encode("latin1"))

        # Set PDF metadata
        out_doc.set_metadata({
            "format": "PDF 1.4",
            "title": "Extras de cont",
            "author": "",
            "subject": "",
            "keywords": "",
            "creator": "",
            "producer": "iText 2.1.7 by 1T3XT"
        })

        out_doc.save(output_pdf_path, deflate=True)
        out_doc.close()
        return output_pdf_path
