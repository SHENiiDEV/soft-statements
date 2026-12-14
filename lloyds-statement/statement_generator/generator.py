"""
Main LloydsStatementGenerator interface.
"""

import os
import json
from typing import Dict, Any, Union
import pymupdf

from .models import Statement
from .layout_engine import LayoutEngine
from .renderer import LloydsRenderer
from .constants import LOGO_PATH

class LloydsStatementGenerator:
    def __init__(self, logo_path: str = LOGO_PATH):
        self.logo_path = logo_path
        self.layout_engine = LayoutEngine()
        self.renderer = LloydsRenderer(logo_path=self.logo_path)

    def generate(self, statement: Union[Statement, Dict[str, Any]]) -> pymupdf.Document:
        if isinstance(statement, dict):
            statement = Statement.from_dict(statement)
        
        pages = self.layout_engine.paginate(statement)
        doc = self.renderer.render(statement, pages)
        return doc

    def generate_file(self, input_data: Union[str, Dict[str, Any], Statement], output_pdf_path: str):
        if isinstance(input_data, str):
            with open(input_data, "r", encoding="utf-8") as f:
                data = json.load(f)
            statement = Statement.from_dict(data)
        elif isinstance(input_data, dict):
            statement = Statement.from_dict(input_data)
        elif isinstance(input_data, Statement):
            statement = input_data
        else:
            raise ValueError(f"Unsupported input data type: {type(input_data)}")

        doc = self.generate(statement)
        doc.save(output_pdf_path)
        doc.close()
