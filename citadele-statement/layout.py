"""
Layout and pagination engine for Citadele Bank statements.
Calculates text wrapping, cell baseline coordinates, row heights, and document pagination.
"""
from typing import List, Dict, Any, Tuple
import pymupdf
from constants import (
    COL_X, CELL_PADDING_LEFT, CELL_PADDING_RIGHT,
    FONT_SIZE_BODY, LINE_PITCH, ROW_BASE_HEIGHT,
    PAGE1_FIRST_ROW_Y, CONTINUATION_FIRST_ROW_Y, PAGE_BOTTOM_LIMIT,
    DEB_SUMA_RIGHT_EDGE, KRED_SUMA_RIGHT_EDGE
)

def wrap_text_to_width(text: str, font: pymupdf.Font, font_size: float, max_width: float) -> List[str]:
    """
    Wraps text into lines that do not exceed max_width.
    Preserves existing newlines if present.
    """
    if not text:
        return []
    
    lines = []
    paragraphs = str(text).split("\n")
    for para in paragraphs:
        words = para.split(" ")
        curr_line = ""
        for word in words:
            if not word:
                continue
            test_line = f"{curr_line} {word}".strip() if curr_line else word
            w = font.text_length(test_line, font_size)
            if w <= max_width:
                curr_line = test_line
            else:
                if curr_line:
                    lines.append(curr_line)
                    curr_line = word
                else:
                    # Single word exceeds width: hard break
                    lines.append(word)
                    curr_line = ""
        if curr_line:
            lines.append(curr_line)
    return lines

class LayoutRow:
    """Represents a computed layout row with precalculated lines and coordinates."""
    def __init__(self, tx: Dict[str, Any], font_reg: pymupdf.Font):
        self.raw_tx = tx
        
        # Prepare cells for each column (0 to 7)
        # Column 0: Date
        c0_w = (COL_X[1] - COL_X[0]) - (CELL_PADDING_LEFT + CELL_PADDING_RIGHT)
        if isinstance(tx.get("date"), list):
            self.col0_lines = tx["date"]
        else:
            self.col0_lines = wrap_text_to_width(tx.get("date", ""), font_reg, FONT_SIZE_BODY, c0_w)
            
        # Column 1: Type (Tipas)
        c1_w = (COL_X[2] - COL_X[1]) - (CELL_PADDING_LEFT + CELL_PADDING_RIGHT)
        if isinstance(tx.get("type"), list):
            self.col1_lines = tx["type"]
        else:
            self.col1_lines = wrap_text_to_width(tx.get("type", ""), font_reg, FONT_SIZE_BODY, c1_w)
            
        # Column 2: Payer/Beneficiary (Gavėjas / mokėtojas)
        c2_w = (COL_X[3] - COL_X[2]) - (CELL_PADDING_LEFT + CELL_PADDING_RIGHT)
        payer_val = tx.get("payer") or tx.get("counterparty") or ""
        if isinstance(payer_val, list):
            self.col2_lines = payer_val
        else:
            self.col2_lines = wrap_text_to_width(payer_val, font_reg, FONT_SIZE_BODY, c2_w)
            
        # Column 3: Purpose / Details (Paskirtis)
        c3_w = (COL_X[4] - COL_X[3]) - (CELL_PADDING_LEFT + CELL_PADDING_RIGHT)
        details_val = tx.get("details") or tx.get("purpose") or ""
        if isinstance(details_val, list):
            self.col3_lines = details_val
        else:
            self.col3_lines = wrap_text_to_width(details_val, font_reg, FONT_SIZE_BODY, c3_w)
            
        # Column 4: Payment No (Mokėjimo nr.)
        c4_w = (COL_X[5] - COL_X[4]) - (CELL_PADDING_LEFT + CELL_PADDING_RIGHT)
        pay_no_val = tx.get("pay_no") or tx.get("payment_no") or ""
        if isinstance(pay_no_val, list):
            self.col4_lines = pay_no_val
        elif pay_no_val:
            self.col4_lines = [str(pay_no_val)]
        else:
            self.col4_lines = []
            
        # Column 5: Bank Reference (Banko nuor.)
        c5_w = (COL_X[6] - COL_X[5]) - (CELL_PADDING_LEFT + CELL_PADDING_RIGHT)
        ref_val = tx.get("ref") or tx.get("bank_ref") or ""
        if isinstance(ref_val, list):
            self.col5_lines = ref_val
        else:
            self.col5_lines = wrap_text_to_width(ref_val, font_reg, FONT_SIZE_BODY, c5_w)
            
        # Column 6: Debit amount (Deb. suma)
        self.deb_val = tx.get("deb") or tx.get("debit")
        if self.deb_val is not None and str(self.deb_val).strip() and str(self.deb_val) != "0.00" and str(self.deb_val) != "0":
            self.col6_lines = [str(self.deb_val).strip()]
        else:
            self.col6_lines = []
            
        # Column 7: Credit amount (Kred. suma)
        self.kred_val = tx.get("kred") or tx.get("credit")
        if self.kred_val is not None and str(self.kred_val).strip() and str(self.kred_val) != "0.00" and str(self.kred_val) != "0":
            self.col7_lines = [str(self.kred_val).strip()]
        else:
            self.col7_lines = []

        # Calculate max lines
        self.max_lines = max([
            len(self.col0_lines),
            len(self.col1_lines),
            len(self.col2_lines),
            len(self.col3_lines),
            len(self.col4_lines),
            len(self.col5_lines),
            len(self.col6_lines),
            len(self.col7_lines),
            1
        ])
        
        self.height = ROW_BASE_HEIGHT + (self.max_lines - 1) * LINE_PITCH

def plan_document_pages(rows: List[LayoutRow]) -> List[List[LayoutRow]]:
    """
    Distributes rows across pages according to exact height limits.
    Page 1 starts at 203.36 pt. Continuation pages start at 28.35 pt.
    """
    pages: List[List[LayoutRow]] = []
    curr_page_rows: List[LayoutRow] = []
    
    # Page 1 capacity
    curr_y = PAGE1_FIRST_ROW_Y
    is_page_1 = True
    
    for row in rows:
        limit = PAGE_BOTTOM_LIMIT
        if curr_y + row.height > limit and curr_page_rows:
            # Row doesn't fit on current page, move to next page
            pages.append(curr_page_rows)
            curr_page_rows = [row]
            curr_y = CONTINUATION_FIRST_ROW_Y + row.height
            is_page_1 = False
        else:
            curr_page_rows.append(row)
            curr_y += row.height
            
    if curr_page_rows or not pages:
        pages.append(curr_page_rows)
        
    return pages
