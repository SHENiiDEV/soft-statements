"""
engine.py - Data models, Financial Engine (Decimal), and Pagination Engine for LHV Statements.
"""

from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional
from dataclasses import dataclass, field
import constants

def format_currency_amount(amount: Decimal) -> str:
    """
    Format Decimal to Estonian bank standard:
    - 2 decimal places
    - space as thousands separator
    - minus sign directly precedes first digit if negative (e.g. -2 697.78)
    - ASCII space (code 32)
    """
    is_negative = amount < Decimal("0.00")
    abs_amt = abs(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    
    parts = f"{abs_amt:.2f}".split(".")
    integer_part = parts[0]
    decimal_part = parts[1]
    
    # Insert spaces every 3 digits from the right
    reversed_int = integer_part[::-1]
    grouped = " ".join(reversed_int[i:i+3] for i in range(0, len(reversed_int), 3))
    formatted_int = grouped[::-1]
    
    result = f"{formatted_int}.{decimal_part}"
    if is_negative:
        result = f"-{result}"
    return result


@dataclass
class Transaction:
    date: str  # e.g. "06.08.2026"
    sender_receiver_name: str  # e.g. "Vassiljev Sebastian"
    sender_receiver_iban: Optional[str] = None  # e.g. "EE682200221034395609"
    description_lines: List[str] = field(default_factory=list)  # 1 to N lines
    bank_reference_no: str = ""  # e.g. "1473283421"
    amount: Decimal = Decimal("0.00")
    # Styling overrides if needed for exact matching
    sender_font_style: str = "Regular"  # "Regular", "SemiBold", "Bold"
    sender_font_size: float = 7.5
    iban_font_size: float = 7.0
    sender_x: Optional[float] = None
    bank_ref_x: Optional[float] = None

    @property
    def line_count(self) -> int:
        """Calculate visual row lines count based on sender lines vs description lines."""
        sender_lines = 2 if self.sender_receiver_iban else 1
        desc_lines = max(1, len(self.description_lines))
        return max(sender_lines, desc_lines)

    @property
    def row_height(self) -> float:
        """Calculate row height dynamically."""
        cnt = self.line_count
        if cnt == 1:
            return constants.ROW_HEIGHT_1_LINE
        elif cnt == 2:
            return constants.ROW_HEIGHT_2_LINES
        else:
            return constants.ROW_HEIGHT_2_LINES + (cnt - 2) * constants.ROW_LINE_STEP


@dataclass
class StatementMetadata:
    company_name: str
    address_lines: List[str]
    account_number: str
    swift_bic: str
    registry_code: str
    period_start: str
    period_end: str
    currency: str = "EUR"
    opening_balance: Optional[Decimal] = None


class FinancialEngine:
    @staticmethod
    def calculate_turnovers(transactions: List[Transaction]):
        """Calculate debit and credit turnovers strictly using Decimal."""
        debit_sum = Decimal("0.00")
        credit_sum = Decimal("0.00")
        
        for t in transactions:
            if t.amount < Decimal("0.00"):
                debit_sum += t.amount
            else:
                credit_sum += t.amount
                
        return debit_sum, credit_sum


class LayoutEngine:
    PAGE_1_TABLE_START_Y = constants.TABLE_HEADER_BOTTOM_Y  # 257.9634
    PAGE_CONT_TABLE_START_Y = 100.0  # For continuation pages
    MAX_Y_BEFORE_FOOTER = 760.0      # Leave room for footer
    TURNOVER_TOTAL_HEIGHT = 2 * constants.ROW_HEIGHT_TURNOVER  # ~35.02 pt

    @classmethod
    def paginate(cls, transactions: List[Transaction], has_balances: bool = False):
        """
        Split transactions into pages.
        Returns a list of pages, where each page contains a slice of transactions
        and a boolean flag indicating if it is the last page (where turnovers are rendered).
        """
        pages = []
        current_page_txs = []
        opening_offset = constants.ROW_HEIGHT_TURNOVER if has_balances else 0.0
        summary_height = (3 if has_balances else 2) * constants.ROW_HEIGHT_TURNOVER
        current_y = cls.PAGE_1_TABLE_START_Y + opening_offset
        page_num = 1

        for i, tx in enumerate(transactions):
            tx_h = tx.row_height
            is_last_tx = (i == len(transactions) - 1)
            needed_space = tx_h + (summary_height if is_last_tx else 0.0)
            
            if current_y + needed_space > cls.MAX_Y_BEFORE_FOOTER and current_page_txs:
                # Page break
                pages.append({
                    "page_num": page_num,
                    "transactions": current_page_txs,
                    "has_turnover": False,
                    "start_y": cls.PAGE_1_TABLE_START_Y if page_num == 1 else cls.PAGE_CONT_TABLE_START_Y
                })
                page_num += 1
                current_page_txs = [tx]
                current_y = cls.PAGE_CONT_TABLE_START_Y + tx_h
            else:
                current_page_txs.append(tx)
                current_y += tx_h

        if current_page_txs:
            pages.append({
                "page_num": page_num,
                "transactions": current_page_txs,
                "has_turnover": True,
                "start_y": cls.PAGE_1_TABLE_START_Y if page_num == 1 else cls.PAGE_CONT_TABLE_START_Y
            })

        return pages
