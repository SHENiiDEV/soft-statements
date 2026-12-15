"""
Pixel-Perfect Citadele Bank Statement Generator.
Supports multi-currency, dynamic pagination, and reverse-engineered vector geometry.
"""
import pymupdf
import json
import os
import sys
from typing import Dict, Any, Optional

from constants import (
    PAGE_WIDTH, PAGE_HEIGHT, COL_X,
    CELL_PADDING_LEFT, CELL_PADDING_RIGHT,
    DEB_SUMA_RIGHT_EDGE, KRED_SUMA_RIGHT_EDGE,
    TOTALS_LABEL_RIGHT_EDGE, TOTALS_VALUE_RIGHT_EDGE, TOTALS_WIDE_VALUE_RIGHT_EDGE,
    FOOTER_LEFT_MARGIN, OPENING_BALANCE_LABEL_X, OPENING_BALANCE_VAL_RIGHT,
    FONT_SIZE_BODY, FONT_SIZE_SMALL, LINE_PITCH,
    COLOR_BORDER, COLOR_BLACK, COLOR_BLUE, BORDER_LINE_WIDTH,
    PAGE1_FIRST_ROW_Y, CONTINUATION_FIRST_ROW_Y, PAGE_BOTTOM_LIMIT,
    FONT_REGULAR_PATH, FONT_BOLD_PATH
)
from logo import draw_citadele_logo
from finance import calculate_financial_summary, to_decimal, format_amount
from layout import LayoutRow, plan_document_pages

LATVIAN = {
    'Sąskaitos išrašas': 'Konta pārskats',
    'Asmens kodas / dokumento nr.:': 'Personas kods / Reģ. Nr.:',
    'Sąskaitos numeris (IBAN):': 'Konta numurs (IBAN):',
    'Sąskaitos tipas:': 'Konta veids:', 'Atsiskaitomoji sąskaita': 'Norēķinu konts',
    'Valiuta:': 'Valūta:', 'Nuo': 'No', 'iki': 'līdz',
    'Pradinis likutis:': 'Sākuma atlikums:',
    'Data': 'Datums', 'Tipas': 'Veids', 'Gavėjas / mokėtojas': 'Saņēmējs / maksātājs',
    'Paskirtis': 'Maksājuma mērķis', 'Mokėjimo nr.': 'Maksājuma nr.',
    'Banko nuor.': 'Bankas ats.', 'Deb. suma': 'Debets', 'Kred. suma': 'Kredīts',
    'Debeto apyvarta:': 'Debeta apgrozījums:', 'Kredito apyvarta:': 'Kredīta apgrozījums:',
    'Galutinis likutis:': 'Beigu atlikums:', 'Komisinis atlyginimas': 'Komisijas maksa',
    'Bendra įvykdytų mokėjimų suma be komisinių mokesčių': 'Izpildīto maksājumu kopsumma bez komisijas maksām',
    'banka" Lietuvos': 'banka" Lietuvas', 'filialasRegistracijos': 'filiāle. Reģistrācijas',
    'kodas: 304940934': 'kods: 304940934', 'PVM mokėtojo kodas': 'PVN maksātāja kods',
    'Telefonas: (+370) 5 221 9091': 'Tālrunis: (+370) 5 221 9091',
}

class CitadeleStatementGenerator:
    def __init__(self, font_regular_path: str = FONT_REGULAR_PATH, font_bold_path: str = FONT_BOLD_PATH):
        self.font_reg_path = font_regular_path
        self.font_bold_path = font_bold_path
        self.f_reg = pymupdf.Font(fontfile=self.font_reg_path)
        self.f_bold = pymupdf.Font(fontfile=self.font_bold_path)

    def generate(self, data: Dict[str, Any]) -> pymupdf.Document:
        """
        Generates a pixel-perfect Citadele statement PDF document from data dictionary.
        """
        doc = pymupdf.open()
        latvian = data.get('country') == 'LV'
        def tr(text):
            return LATVIAN.get(text,text) if latvian else text
        
        # 1. Parse metadata and financial summary
        currency = data.get("currency", "EUR").upper()
        account_holder = data.get("account_holder", "")
        doc_nr = data.get("doc_nr") or data.get("id_code") or ""
        if latvian and not str(doc_nr).strip():
            raise ValueError('Personal/registration code is required for this test template')
        address = data.get("address", "")
        iban = data.get("iban", "")
        account_type = data.get("account_type", tr("Atsiskaitomoji sąskaita"))
        date_from = data.get("date_from", "")
        date_to = data.get("date_to", "")
        opening_bal = data.get("opening_balance", "0.00")
        timestamp = data.get("timestamp") or data.get("generated_at") or f"{date_to} / 14:11"
        
        raw_txs = data.get("transactions", [])
        fin = calculate_financial_summary(raw_txs, opening_bal, currency)
        
        # 2. Plan Layout Rows & Pagination
        layout_rows = [LayoutRow(tx, self.f_reg) for tx in raw_txs]
        planned_pages = plan_document_pages(layout_rows)
        
        total_planned_pages = len(planned_pages)
        
        # Helper to setup a page
        def create_page():
            p = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
            p.insert_font(fontname="F_REG", fontfile=self.font_reg_path)
            p.insert_font(fontname="F_BOLD", fontfile=self.font_bold_path)
            return p
            
        # --- Page 1 Rendering ---
        p1 = create_page()
        
        # Logo
        draw_citadele_logo(p1)
        
        # Client Header
        p1.insert_text(pymupdf.Point(56.69, 95.63), tr("Sąskaitos išrašas"), fontname="F_BOLD", fontsize=FONT_SIZE_BODY)
        p1.insert_text(pymupdf.Point(56.69, 105.23), account_holder, fontname="F_REG", fontsize=FONT_SIZE_BODY)
        p1.insert_text(pymupdf.Point(56.69, 114.83), f"{tr('Asmens kodas / dokumento nr.:')} {doc_nr}", fontname="F_REG", fontsize=FONT_SIZE_BODY)
        p1.insert_text(pymupdf.Point(56.69, 124.43), address, fontname="F_REG", fontsize=FONT_SIZE_BODY)
        p1.insert_text(pymupdf.Point(56.69, 134.03), f"{tr('Sąskaitos numeris (IBAN):')} {iban}", fontname="F_REG", fontsize=FONT_SIZE_BODY)
        p1.insert_text(pymupdf.Point(56.69, 143.63), f"{tr('Sąskaitos tipas:')} {account_type}", fontname="F_REG", fontsize=FONT_SIZE_BODY)
        p1.insert_text(pymupdf.Point(56.69, 153.23), f"{tr('Valiuta:')} {currency}", fontname="F_REG", fontsize=FONT_SIZE_BODY)
        
        # Period and Opening Balance
        period_str = f"{tr('Nuo')} {date_from} {tr('iki')} {date_to}"
        p1.insert_text(pymupdf.Point(56.69, 184.03), period_str, fontname="F_REG", fontsize=FONT_SIZE_BODY)
        p1.insert_text(pymupdf.Point(OPENING_BALANCE_LABEL_X, 184.03), tr("Pradinis likutis:"), fontname="F_BOLD", fontsize=FONT_SIZE_BODY)
        
        init_bal_str = fin["opening_balance_str"]
        init_bal_w = self.f_bold.text_length(init_bal_str, FONT_SIZE_BODY)
        p1.insert_text(pymupdf.Point(OPENING_BALANCE_VAL_RIGHT - init_bal_w, 184.03), init_bal_str, fontname="F_BOLD", fontsize=FONT_SIZE_BODY)
        
        # Table Header
        shape_hdr = p1.new_shape()
        for i in range(len(COL_X) - 1):
            shape_hdr.draw_rect(pymupdf.Rect(COL_X[i], 188.76, COL_X[i+1], 203.36))
        shape_hdr.finish(color=COLOR_BORDER, width=BORDER_LINE_WIDTH)
        shape_hdr.commit()
        
        headers_left = [
            (tr("Data"), 59.19),
            (tr("Tipas"), 110.21),
            (tr("Gavėjas / mokėtojas"), 220.77),
            (tr("Paskirtis"), 407.85),
            (tr("Mokėjimo nr."), 532.58),
            (tr("Banko nuor."), 617.62)
        ]
        for h_txt, h_x in headers_left:
            p1.insert_text(pymupdf.Point(h_x, 198.13), h_txt, fontname="F_BOLD", fontsize=FONT_SIZE_BODY)

        deb_hdr_w = self.f_bold.text_length(tr("Deb. suma"), FONT_SIZE_BODY)
        kred_hdr_w = self.f_bold.text_length(tr("Kred. suma"), FONT_SIZE_BODY)
        p1.insert_text(pymupdf.Point(DEB_SUMA_RIGHT_EDGE - deb_hdr_w, 198.13), tr("Deb. suma"), fontname="F_BOLD", fontsize=FONT_SIZE_BODY)
        p1.insert_text(pymupdf.Point(KRED_SUMA_RIGHT_EDGE - kred_hdr_w, 198.13), tr("Kred. suma"), fontname="F_BOLD", fontsize=FONT_SIZE_BODY)

        # Helper to render transaction rows on a page
        def render_rows_on_page(page, rows_to_render, start_y):
            curr_y = start_y
            for row in rows_to_render:
                y_bot = curr_y + row.height
                
                # Draw cell borders
                shape_r = page.new_shape()
                for c in range(len(COL_X) - 1):
                    shape_r.draw_rect(pymupdf.Rect(COL_X[c], curr_y, COL_X[c+1], y_bot))
                shape_r.finish(color=COLOR_BORDER, width=BORDER_LINE_WIDTH)
                shape_r.commit()
                
                # Render vertically centered column text
                def render_col(lines, c_idx):
                    if not lines:
                        return
                    k = len(lines)
                    y_first = curr_y + 9.37 + ((row.max_lines - k) * LINE_PITCH / 2.0)
                    x_pos = COL_X[c_idx] + CELL_PADDING_LEFT
                    for l_idx, line_txt in enumerate(lines):
                        page.insert_text(pymupdf.Point(x_pos, y_first + l_idx * LINE_PITCH), line_txt, fontname="F_REG", fontsize=FONT_SIZE_BODY)

                render_col(row.col0_lines, 0)
                render_col(row.col1_lines, 1)
                render_col(row.col2_lines, 2)
                render_col(row.col3_lines, 3)
                render_col(row.col4_lines, 4)
                render_col(row.col5_lines, 5)
                
                # Amounts
                y_amount = curr_y + 9.37 + ((row.max_lines - 1) * LINE_PITCH / 2.0)
                if row.col6_lines:
                    deb_text = row.col6_lines[0]
                    # Format as standard currency if unformatted float
                    try:
                        deb_formatted = format_amount(to_decimal(deb_text))
                    except Exception:
                        deb_formatted = deb_text
                    w = self.f_reg.text_length(deb_formatted, FONT_SIZE_BODY)
                    page.insert_text(pymupdf.Point(DEB_SUMA_RIGHT_EDGE - w, y_amount), deb_formatted, fontname="F_REG", fontsize=FONT_SIZE_BODY)
                    
                if row.col7_lines:
                    kred_text = row.col7_lines[0]
                    try:
                        kred_formatted = format_amount(to_decimal(kred_text))
                    except Exception:
                        kred_formatted = kred_text
                    w = self.f_reg.text_length(kred_formatted, FONT_SIZE_BODY)
                    page.insert_text(pymupdf.Point(KRED_SUMA_RIGHT_EDGE - w, y_amount), kred_formatted, fontname="F_REG", fontsize=FONT_SIZE_BODY)
                    
                curr_y = y_bot
            return curr_y

        # Render Page 1 rows
        last_page = p1
        curr_y = render_rows_on_page(p1, planned_pages[0], PAGE1_FIRST_ROW_Y)
        
        # Render Continuation pages if any
        for page_idx in range(1, total_planned_pages):
            p_cont = create_page()
            last_page = p_cont
            curr_y = render_rows_on_page(p_cont, planned_pages[page_idx], CONTINUATION_FIRST_ROW_Y)

        # Helper to render summary totals
        def render_summary_totals(page, y_start):
            y_s0 = y_start
            
            # Line 1: Debeto apyvarta:
            lbl1 = tr("Debeto apyvarta:")
            page.insert_text(pymupdf.Point(TOTALS_LABEL_RIGHT_EDGE - self.f_reg.text_length(lbl1, FONT_SIZE_BODY), y_s0), lbl1, fontname="F_REG", fontsize=FONT_SIZE_BODY)
            val1 = fin["debit_turnover_str"]
            page.insert_text(pymupdf.Point(TOTALS_VALUE_RIGHT_EDGE - self.f_reg.text_length(val1, FONT_SIZE_BODY), y_s0), val1, fontname="F_REG", fontsize=FONT_SIZE_BODY)
            
            # Line 2: Kredito apyvarta: (+13.44 pt)
            y_s1 = y_s0 + 13.44
            lbl2 = tr("Kredito apyvarta:")
            page.insert_text(pymupdf.Point(TOTALS_LABEL_RIGHT_EDGE - self.f_reg.text_length(lbl2, FONT_SIZE_BODY), y_s1), lbl2, fontname="F_REG", fontsize=FONT_SIZE_BODY)
            val2 = fin["credit_turnover_str"]
            page.insert_text(pymupdf.Point(TOTALS_VALUE_RIGHT_EDGE - self.f_reg.text_length(val2, FONT_SIZE_BODY), y_s1), val2, fontname="F_REG", fontsize=FONT_SIZE_BODY)

            # Line 3: Galutinis likutis: (+13.44 pt)
            y_s2 = y_s1 + 13.44
            lbl3 = tr("Galutinis likutis:")
            page.insert_text(pymupdf.Point(TOTALS_LABEL_RIGHT_EDGE - self.f_bold.text_length(lbl3, FONT_SIZE_BODY), y_s2), lbl3, fontname="F_BOLD", fontsize=FONT_SIZE_BODY)
            val3 = fin["closing_balance_str"]
            page.insert_text(pymupdf.Point(TOTALS_VALUE_RIGHT_EDGE - self.f_bold.text_length(val3, FONT_SIZE_BODY), y_s2), val3, fontname="F_BOLD", fontsize=FONT_SIZE_BODY)

            # Line 4: Komisinis atlyginimas (+9.60 pt)
            y_s3 = y_s2 + 9.60
            lbl4 = tr("Komisinis atlyginimas")
            page.insert_text(pymupdf.Point(TOTALS_VALUE_RIGHT_EDGE - self.f_reg.text_length(lbl4, FONT_SIZE_BODY), y_s3), lbl4, fontname="F_REG", fontsize=FONT_SIZE_BODY)
            
            # Line 5: Fee value (e.g. 0.00 EUR or -0.80 EUR) (+9.60 pt)
            y_s4 = y_s3 + 9.60
            val4 = fin["fee_total_str"]
            page.insert_text(pymupdf.Point(TOTALS_VALUE_RIGHT_EDGE - self.f_reg.text_length(val4, FONT_SIZE_BODY), y_s4), val4, fontname="F_REG", fontsize=FONT_SIZE_BODY)

            # Line 6: Bendra įvykdytų mokėjimų suma be komisinių mokesčių (+9.60 pt)
            y_s5 = y_s4 + 9.60
            lbl5 = tr("Bendra įvykdytų mokėjimų suma be komisinių mokesčių")
            page.insert_text(pymupdf.Point(TOTALS_WIDE_VALUE_RIGHT_EDGE - self.f_reg.text_length(lbl5, FONT_SIZE_BODY), y_s5), lbl5, fontname="F_REG", fontsize=FONT_SIZE_BODY)

            # Line 7: Net payments value (+9.60 pt)
            y_s6 = y_s5 + 9.60
            val5 = fin["net_payments_str"]
            page.insert_text(pymupdf.Point(TOTALS_WIDE_VALUE_RIGHT_EDGE - self.f_reg.text_length(val5, FONT_SIZE_BODY), y_s6), val5, fontname="F_REG", fontsize=FONT_SIZE_BODY)

            return y_s6

        # Helper to render legal footer & bank details
        def render_legal_footer(page, y_start):
            l1 = "Jūsų indėlis yra apdraustas. Tai reiškia, kad nesant galimybei atgauti banko indėlį, už jį bus išmokėta indėlių draudimo išmoka pagal Latvijos Indėlių garantijų įstatymą. Išsamią informaciją apie draudžiamą sumą,"
            l2 = "sąlygas, išmokėjimo tvarką ir Latvijos Indėlių draudimo fondo kontaktus rasite mūsų svetainėje skiltyje Taupymas > Indėlininkų apsauga. "
            url = "www.citadele.lt"
            if latvian:
                l1 = 'Šis ir testēšanai paredzēts konta pārskata paraugs. Tas nav bankas izsniegts dokuments.'
                l2 = 'Paraugā izmantota esošā Lietuvas veidne ar latviskiem uzrakstiem. '
            
            x_foot = FOOTER_LEFT_MARGIN
            page.insert_text(pymupdf.Point(x_foot, y_start), l1, fontname="F_REG", fontsize=FONT_SIZE_BODY)
            page.insert_text(pymupdf.Point(x_foot, y_start + 9.60), l2, fontname="F_REG", fontsize=FONT_SIZE_BODY)
            url_x = x_foot + self.f_reg.text_length(l2, FONT_SIZE_BODY)
            page.insert_text(pymupdf.Point(url_x, y_start + 9.60), url, fontname="F_REG", fontsize=FONT_SIZE_BODY, color=COLOR_BLUE)

            # Bank details (size 6.0 pt)
            y_bank = y_start + 46.08
            page.insert_text(pymupdf.Point(x_foot, y_bank), "AS \"Citadele", fontname="F_REG", fontsize=FONT_SIZE_SMALL)
            page.insert_text(pymupdf.Point(x_foot, y_bank + 7.20), tr("banka\" Lietuvos"), fontname="F_REG", fontsize=FONT_SIZE_SMALL)
            page.insert_text(pymupdf.Point(x_foot, y_bank + 14.40), tr("filialasRegistracijos"), fontname="F_REG", fontsize=FONT_SIZE_SMALL)
            page.insert_text(pymupdf.Point(x_foot, y_bank + 21.60), tr("kodas: 304940934"), fontname="F_REG", fontsize=FONT_SIZE_SMALL)
            page.insert_text(pymupdf.Point(x_foot, y_bank + 28.80), tr("PVM mokėtojo kodas"), fontname="F_REG", fontsize=FONT_SIZE_SMALL)
            page.insert_text(pymupdf.Point(x_foot, y_bank + 36.00), "LT100012055611", fontname="F_REG", fontsize=FONT_SIZE_SMALL)

            page.insert_text(pymupdf.Point(129.56, y_bank + 28.80), "Konstitucijos pr. 18B,", fontname="F_REG", fontsize=FONT_SIZE_SMALL)
            page.insert_text(pymupdf.Point(129.56, y_bank + 36.00), "LT-09308 Vilnius, Lietuva", fontname="F_REG", fontsize=FONT_SIZE_SMALL)

            page.insert_text(pymupdf.Point(200.42, y_bank + 36.00), tr("Telefonas: (+370) 5 221 9091"), fontname="F_REG", fontsize=FONT_SIZE_SMALL)
            page.insert_text(pymupdf.Point(x_foot, 585.84), timestamp, fontname="F_REG", fontsize=FONT_SIZE_SMALL)

        # Decide placement of Summary and Footer
        # Summary block height is ~66 pt
        totals_height = 66.0
        footer_height = 96.5
        
        # Check if totals fit on last page (bottom limit ~ 480 pt so footer also fits)
        if curr_y + 10.08 + totals_height <= 475.0:
            # Totals fit on last_page
            y_totals_end = render_summary_totals(last_page, curr_y + 10.08)
            
            # Pinned to 489.36 pt on 1-page statements if space permits
            y_foot_target = max(489.36, y_totals_end + 15.0)
            if y_foot_target + footer_height <= 590.0:
                render_legal_footer(last_page, y_foot_target)
            else:
                p_foot = create_page()
                render_legal_footer(p_foot, 51.96)
        else:
            # Totals need a new page
            p_tot = create_page()
            y_totals_end = render_summary_totals(p_tot, 61.42)
            y_foot_target = max(166.96, y_totals_end + 39.94)
            if y_foot_target + footer_height <= 590.0:
                render_legal_footer(p_tot, y_foot_target)
            else:
                p_foot = create_page()
                render_legal_footer(p_foot, 51.96)

        if latvian:
            for page in doc:
                page.insert_textbox(pymupdf.Rect(430,4,813,25),
                    'TESTA PARAUGS / ТЕСТОВЫЙ ОБРАЗЕЦ',fontname='F_BOLD',fontsize=8,
                    align=2,color=(0.7,0,0.12),overlay=True)
                page.insert_text(pymupdf.Point(215,330),'TESTA PARAUGS',fontname='F_BOLD',
                    fontsize=44,color=(0.7,0,0.12),fill_opacity=0.16,overlay=True)
        return doc

    def render_to_file(self, data: Dict[str, Any], output_path: str):
        doc = self.generate(data)
        doc.save(output_path)
        doc.close()
        print(f"Statement rendered successfully to: {output_path}")

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Citadele Bank Statement Generator (Pixel-Perfect)")
    parser.add_argument("--input", "-i", type=str, required=True, help="Path to input JSON file with statement data")
    parser.add_argument("--output", "-o", type=str, default="statement.pdf", help="Path to output PDF file")
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        data = json.load(f)

    gen = CitadeleStatementGenerator()
    gen.render_to_file(data, args.output)

if __name__ == "__main__":
    main()
