"""
Layout and pagination engine for Citadele Bank statements.
Calculates text wrapping, cell baseline coordinates, row heights, and document pagination.
"""
from typing import List, Dict, Any, Tuple
import pymupdf
from copy import copy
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
                curr_line = ""
                for char in word:
                    if curr_line and font.text_length(curr_line + char, font_size) > max_width:
                        lines.append(curr_line)
                        curr_line = ""
                    curr_line += char
        if curr_line:
            lines.append(curr_line)
    return lines

class LayoutRow:
    """Represents a computed layout row with precalculated lines and coordinates."""
    def __init__(self, tx: Dict[str, Any], font_reg: pymupdf.Font):
        self.raw_tx = tx
        
        values = (tx.get("date"), tx.get("type"), tx.get("payer") or tx.get("counterparty"),
                  tx.get("details") or tx.get("purpose"), tx.get("pay_no") or tx.get("payment_no"),
                  tx.get("ref") or tx.get("bank_ref"))
        for index, value in enumerate(values):
            width = COL_X[index + 1] - COL_X[index] - CELL_PADDING_LEFT - CELL_PADDING_RIGHT
            if isinstance(value, list):
                value = "\n".join(map(str, value))
            setattr(self, f"col{index}_lines", wrap_text_to_width(value, font_reg, FONT_SIZE_BODY, width))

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
    pages = [[]]
    y = PAGE1_FIRST_ROW_Y
    for row in rows:
        if y + row.height > PAGE_BOTTOM_LIMIT and pages[-1]:
            pages.append([])
            y = CONTINUATION_FIRST_ROW_Y
        if y + row.height <= PAGE_BOTTOM_LIMIT:
            pages[-1].append(row)
            y += row.height
            continue

        # A single oversized operation can span pages. Amounts appear only once.
        start = 0
        while start < row.max_lines:
            available = 1 + int((PAGE_BOTTOM_LIMIT - y - ROW_BASE_HEIGHT) / LINE_PITCH)
            count = min(available, row.max_lines - start)
            piece = copy(row)
            for column in range(8):
                field = f"col{column}_lines"
                setattr(piece, field, getattr(row, field)[start:start + count])
            piece.max_lines = count
            piece.height = ROW_BASE_HEIGHT + (count - 1) * LINE_PITCH
            pages[-1].append(piece)
            y += piece.height
            start += count
            if start < row.max_lines:
                pages.append([])
                y = CONTINUATION_FIRST_ROW_Y
    return pages
