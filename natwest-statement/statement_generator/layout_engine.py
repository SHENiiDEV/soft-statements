"""
Layout and Pagination engine for NatWest Statement Generator.
Calculates text wrapping, row heights, page splits, and section placements.
"""

from typing import List, Dict, Any, Tuple
from decimal import Decimal
import pymupdf

from .constants import (
    PAGE1_TABLE_TOP, PAGE1_TABLE_MAX_BOTTOM, TABLE_HEADER_HEIGHT,
    CONT_TABLE_TOP, CONT_TABLE_MAX_BOTTOM, CONT_BF_ROW_HEIGHT,
    TXN_LINE_HEIGHT, TXN_BASE_ROW_HEIGHT, COL_DESC_MAX_WIDTH,
    DEBIT_TOTAL_HEIGHT, FONT_FILE_REGULAR
)
from .models import Statement, Transaction

class LayoutEngine:
    def __init__(self, font_path: str = FONT_FILE_REGULAR):
        self.font = pymupdf.Font(fontfile=font_path)

    def wrap_description(self, desc: str, max_width: float = COL_DESC_MAX_WIDTH, fontsize: float = 8.0) -> List[str]:
        """
        Splits description into lines fitting within max_width.
        Preserves existing newlines and internal multi-spaces whenever possible.
        """
        # Clean non-breaking spaces
        desc = desc.replace("\xa0", " ")
        input_lines = desc.split("\n")
        output_lines = []
        for raw_line in input_lines:
            raw_line = raw_line.rstrip()
            if not raw_line.strip():
                continue
            # If the raw line already fits within max_width, PRESERVE IT WITH ALL INTERNAL SPACES!
            if self.font.text_length(raw_line, fontsize) <= max_width:
                output_lines.append(raw_line)
                continue

            # If it exceeds max_width, wrap by words
            words = raw_line.split()
            curr_line = ""
            for word in words:
                test_line = f"{curr_line} {word}".strip() if curr_line else word
                w = self.font.text_length(test_line, fontsize)
                if w <= max_width:
                    curr_line = test_line
                else:
                    if curr_line:
                        output_lines.append(curr_line)
                    curr_line = word
            if curr_line:
                output_lines.append(curr_line)
        return output_lines if output_lines else [""]

    def compute_row_height(self, lines: List[str]) -> float:
        """
        Calculates exact NatWest row height.
        1 line: 12.42 pt
        2 lines: 22.02 pt
        3 lines: 31.62 pt
        N lines: 12.42 + (N - 1) * 9.60
        """
        n = max(1, len(lines))
        return round(TXN_BASE_ROW_HEIGHT + (n - 1) * TXN_LINE_HEIGHT, 2)

    def paginate(self, statement: Statement) -> List[Dict[str, Any]]:
        """
        Splits statement into pages.
        Returns a list of page descriptors.
        """
        pages = []
        
        # Prepare processed transaction items
        prepared_txns = []
        for t in statement.transactions:
            lines = self.wrap_description(t.description)
            h = self.compute_row_height(lines)
            prepared_txns.append({
                "txn": t,
                "lines": lines,
                "height": h
            })

        # --- PAGE 1 ---
        p1_table_top = PAGE1_TABLE_TOP + TABLE_HEADER_HEIGHT  # 352.52
        p1_max_bottom = PAGE1_TABLE_MAX_BOTTOM  # 764.14
        curr_y = p1_table_top
        
        p1_txns = []
        txn_idx = 0
        
        while txn_idx < len(prepared_txns):
            item = prepared_txns[txn_idx]
            if curr_y + item["height"] <= p1_max_bottom + 0.5:
                item["y_top"] = curr_y
                item["y_bottom"] = curr_y + item["height"]
                p1_txns.append(item)
                curr_y += item["height"]
                txn_idx += 1
            else:
                break
                
        p1_dict = {
            "page_type": "page1",
            "table_top": PAGE1_TABLE_TOP,
            "table_bottom": curr_y,
            "txns": p1_txns,
            "has_debit_box": False,
            "has_terms_box": False
        }
        pages.append(p1_dict)

        # --- CONTINUATION TRANSACTION PAGES ---
        running_balance = p1_txns[-1]["txn"].balance if p1_txns else statement.statement_info.previous_balance
        running_od = p1_txns[-1]["txn"].is_od if p1_txns else statement.statement_info.previous_balance_od

        while txn_idx < len(prepared_txns):
            cont_txns = []
            curr_y = CONT_TABLE_TOP + TABLE_HEADER_HEIGHT + CONT_BF_ROW_HEIGHT  # 118.28
            max_bottom = CONT_TABLE_MAX_BOTTOM  # 765.35
            
            bf_row = {
                "is_bf": True,
                "y_top": CONT_TABLE_TOP + TABLE_HEADER_HEIGHT,
                "y_bottom": curr_y,
                "balance": running_balance,
                "is_od": running_od
            }

            while txn_idx < len(prepared_txns):
                item = prepared_txns[txn_idx]
                if curr_y + item["height"] <= max_bottom + 0.5:
                    item["y_top"] = curr_y
                    item["y_bottom"] = curr_y + item["height"]
                    cont_txns.append(item)
                    curr_y += item["height"]
                    running_balance = item["txn"].balance
                    running_od = item["txn"].is_od
                    txn_idx += 1
                else:
                    break
                    
            cont_dict = {
                "page_type": "continuation",
                "table_top": CONT_TABLE_TOP,
                "table_bottom": curr_y,
                "bf_row": bf_row,
                "txns": cont_txns,
                "has_debit_box": False,
                "has_terms_box": False
            }
            pages.append(cont_dict)

        # --- PLACE DEBIT INTEREST DETAILS & TERMS ---
        last_txn_page = pages[-1]
        space_remaining = CONT_TABLE_MAX_BOTTOM - last_txn_page["table_bottom"]
        
        if space_remaining >= (DEBIT_TOTAL_HEIGHT + 14.0):
            last_txn_page["has_debit_box"] = True
            last_txn_page["debit_box_top"] = round(last_txn_page["table_bottom"] + 14.18, 2)
            space_after_debit = CONT_TABLE_MAX_BOTTOM - (last_txn_page["debit_box_top"] + DEBIT_TOTAL_HEIGHT)
            
            if space_after_debit >= 270.0:
                last_txn_page["has_terms_box"] = True
                last_txn_page["terms_box_top"] = last_txn_page["debit_box_top"] + DEBIT_TOTAL_HEIGHT + 20.0
                terms_placed = True
            else:
                terms_placed = False
        else:
            terms_placed = False

        if not terms_placed:
            terms_page = {
                "page_type": "terms",
                "has_debit_box": not last_txn_page.get("has_debit_box", False),
                "debit_box_top": 87.86 if not last_txn_page.get("has_debit_box", False) else None,
                "terms_box_top": 102.03,
                "has_terms_box": True
            }
            pages.append(terms_page)

        # --- FINAL BACK PAGE ---
        back_page = {
            "page_type": "back",
            "box_top": 87.86,
            "box_bottom": 569.32
        }
        pages.append(back_page)

        # Assign page numbers
        total_pages = len(pages)
        for i, p in enumerate(pages):
            p["page_no"] = i + 1
            p["total_pages"] = total_pages
            p["page_str"] = f"{i + 1} of {total_pages}"

        return pages
