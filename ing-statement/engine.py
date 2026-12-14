"""
Financial Engine and Layout / Pagination Engine for ING Bank Statements.
Uses Decimal for all calculations.
"""

from decimal import Decimal, ROUND_HALF_UP
from typing import List, Dict, Any, Tuple
import pymupdf
from constants import (
    P1_TRANSACTIONS_TOP,
    PAGE_CONTENT_BOTTOM_LIMIT,
    P_CONT_TRANSACTIONS_TOP,
    P_CONT_FIRST_ROW_EXTRA_PAD,
    ROW_HEIGHT_BASE,
    LINE_STEP,
    LAST_PAGE_SIGNATURE_HEIGHT,
    COL_WIDTHS
)

# Column max printable widths
COL2_MAX_WIDTH = 190.0  # Beneficiary column
COL3_MAX_WIDTH = 150.0  # Details column


def wrap_text_line(text: str, font: pymupdf.Font, font_size: float, max_width: float) -> List[str]:
    """Wraps a single text line into multiple lines if it exceeds max_width."""
    words = text.split(" ")
    lines = []
    curr = []
    for w in words:
        test_str = " ".join(curr + [w]) if curr else w
        if font.text_length(test_str, font_size) <= max_width:
            curr.append(w)
        else:
            if curr:
                lines.append(" ".join(curr))
                curr = [w]
            else:
                lines.append(w)
                curr = []
    if curr:
        lines.append(" ".join(curr))
    return lines if lines else [text]


class Transaction:
    def __init__(
        self,
        date: str,
        reference: str,
        beneficiary_lines: List[str],
        details_lines: List[str],
        amount: Any
    ):
        self.date = date.strip()
        self.reference = str(reference).strip()
        
        # Initialize fonts for width measurement
        f_norm = pymupdf.Font("helv")
        f_bold = pymupdf.Font("hebo")

        # Auto-wrap beneficiary lines
        wrapped_ben = []
        for idx, line in enumerate(beneficiary_lines):
            line_str = line.strip()
            if not line_str:
                continue
            font = f_bold if idx == 0 else f_norm
            wrapped_ben.extend(wrap_text_line(line_str, font, 7.99, COL2_MAX_WIDTH))
        self.beneficiary_lines = wrapped_ben

        # Auto-wrap details lines
        wrapped_det = []
        for line in details_lines:
            line_str = line.strip()
            if not line_str:
                continue
            wrapped_det.extend(wrap_text_line(line_str, f_norm, 7.99, COL3_MAX_WIDTH))
        self.details_lines = wrapped_det
        
        # Decimal conversion
        if isinstance(amount, Decimal):
            self.amount = amount
        else:
            clean_str = str(amount).replace(",", "").strip()
            self.amount = Decimal(clean_str)

    @property
    def is_credit(self) -> bool:
        return self.amount > Decimal("0.00")

    @property
    def is_debit(self) -> bool:
        return self.amount < Decimal("0.00")

    @property
    def num_lines(self) -> int:
        col1_lines = 1 if self.date and not self.reference else (2 if self.date and self.reference else 0)
        return max(col1_lines, len(self.beneficiary_lines), len(self.details_lines), 1)

    def calc_height(self, is_first_on_continuation: bool = False) -> float:
        h = ROW_HEIGHT_BASE + (self.num_lines - 1) * LINE_STEP
        if is_first_on_continuation:
            h += P_CONT_FIRST_ROW_EXTRA_PAD
        return round(h, 2)

    def format_amount(self) -> str:
        # e.g. 18,984.54 or -150.00
        quantized = self.amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return f"{quantized:,.2f}"


class FinancialEngine:
    @staticmethod
    def format_decimal(val: Decimal) -> str:
        quantized = val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return f"{quantized:,.2f}"

    @staticmethod
    def calculate_summary(
        sold_initial: Decimal,
        transactions: List[Transaction],
        data_start: str,
        data_end: str
    ) -> Dict[str, Any]:
        total_credit = Decimal("0.00")
        total_debit = Decimal("0.00")
        credit_count = 0
        debit_count = 0

        for t in transactions:
            if t.is_credit:
                total_credit += t.amount
                credit_count += 1
            elif t.is_debit:
                # In statement summary, debit is represented as negative
                total_debit += t.amount
                debit_count += 1

        sold_final = sold_initial + total_credit + total_debit

        return {
            "data_start": data_start,
            "sold_initial": FinancialEngine.format_decimal(sold_initial),
            "total_creditari_count": credit_count,
            "total_creditari_sum": FinancialEngine.format_decimal(total_credit),
            "total_debitari_count": debit_count,
            "total_debitari_sum": FinancialEngine.format_decimal(total_debit),
            "data_end": data_end,
            "sold_final": FinancialEngine.format_decimal(sold_final),
            "sold_initial_dec": sold_initial,
            "sold_final_dec": sold_final,
        }


class LayoutEngine:
    @staticmethod
    def paginate(transactions: List[Transaction]) -> List[List[Transaction]]:
        """
        Splits transactions across pages according to exact point coordinates:
        - Page 1: from P1_TRANSACTIONS_TOP (345.98) to PAGE_CONTENT_BOTTOM_LIMIT (788.50)
        - Continuation pages: from P_CONT_TRANSACTIONS_TOP (84.91) to PAGE_CONTENT_BOTTOM_LIMIT (788.50)
        - Last page requires LAST_PAGE_SIGNATURE_HEIGHT if signatures fit on it
        """
        pages: List[List[Transaction]] = []
        if not transactions:
            return [[]]

        curr_page: List[Transaction] = []
        is_page_1 = True
        curr_y = P1_TRANSACTIONS_TOP
        i = 0
        n = len(transactions)

        while i < n:
            t = transactions[i]
            is_first = (len(curr_page) == 0 and not is_page_1)
            t_height = t.calc_height(is_first_on_continuation=is_first)
            
            # Check if this could be the last page
            remaining_txs = n - i
            
            if curr_y + t_height <= PAGE_CONTENT_BOTTOM_LIMIT:
                curr_page.append(t)
                curr_y += t_height
                i += 1
            else:
                # Page is full, push page and advance
                pages.append(curr_page)
                curr_page = []
                is_page_1 = False
                curr_y = P_CONT_TRANSACTIONS_TOP

        if curr_page:
            # Check if signature fits on this final page
            if curr_y + LAST_PAGE_SIGNATURE_HEIGHT > PAGE_CONTENT_BOTTOM_LIMIT and len(curr_page) > 0:
                # If signature doesn't fit, push transactions and create empty last page for signature
                pages.append(curr_page)
                pages.append([])
            else:
                pages.append(curr_page)

        return pages
