"""
Main high-level facade for NatWest Statement Generator.
"""

import json
from typing import Dict, Any, Union
import pymupdf

from .models import Statement
from .layout_engine import LayoutEngine
from .renderer import PDFRenderer

class NatWestStatementGenerator:
    def __init__(
        self,
        font_bold_path: str = "extracted/RNHouseSans-Bold.ttf",
        font_regular_path: str = "extracted/RNHouseSans-Regular.ttf",
        font_arial_path: str = "extracted/Arial.ttf",
        logo_path: str = "extracted/img_858.png"
    ):
        self.layout_engine = LayoutEngine(font_path=font_regular_path)
        self.renderer = PDFRenderer(
            font_bold_path=font_bold_path,
            font_regular_path=font_regular_path,
            font_arial_path=font_arial_path,
            logo_path=logo_path
        )

    def generate(self, statement_data: Union[Dict[str, Any], Statement]) -> pymupdf.Document:
        """
        Takes statement dictionary or Statement model,
        paginates, and renders into a PyMuPDF Document.
        """
        if isinstance(statement_data, dict):
            stmt = Statement.from_dict(statement_data)
        else:
            stmt = statement_data

        page_plans = self.layout_engine.paginate(stmt)
        doc = self.renderer.render_statement(stmt, page_plans)
        return doc

    def generate_file(self, input_json_path: str, output_pdf_path: str) -> None:
        """Reads JSON file and writes out pixel-perfect PDF file."""
        with open(input_json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        doc = self.generate(data)
        doc.save(output_pdf_path, deflate=True)
        doc.close()

    def generate_bytes(self, statement_data: Union[Dict[str, Any], Statement]) -> bytes:
        """Returns PDF document as raw bytes."""
        doc = self.generate(statement_data)
        pdf_bytes = doc.tobytes(deflate=True)
        doc.close()
        return pdf_bytes
