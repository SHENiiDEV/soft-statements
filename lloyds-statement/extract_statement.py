#!/usr/bin/env python3
"""
Lloyds Bank Statement Data Extractor.
Extracts structured JSON data from Lloyds PDF statements.
"""

import os
import sys
import json
import re
from decimal import Decimal
from typing import Dict, Any, List
import pymupdf

def extract_statement_data(pdf_path: str) -> Dict[str, Any]:
    doc = pymupdf.open(pdf_path)
    
    data: Dict[str, Any] = {
        "bank_name": "Lloyds Bank",
        "customer": {
            "name": "",
            "address_lines": []
        },
        "account": {
            "account_type": "CLASSIC",
            "sort_code": "",
            "account_number": ""
        },
        "statement_info": {
            "statement_date": "",
            "period_from": "",
            "period_to": ""
        },
        "summary": {
            "money_in": "",
            "money_out": "",
            "balance_start": "",
            "balance_start_date": "",
            "balance_end": "",
            "balance_end_date": ""
        },
        "transactions": []
    }
    
    p0 = doc[0]
    td0 = p0.get_text("dict")
    
    # Extract text items with coordinates
    all_spans_p0 = []
    for b in td0["blocks"]:
        if "lines" in b:
            for l in b["lines"]:
                for s in l["spans"]:
                    if s["size"] >= 1 and s["text"].strip():
                        all_spans_p0.append(s)

    # Statement Date
    for s in all_spans_p0:
        if s["origin"][0] > 250 and s["origin"][1] < 50:
            text = s["text"].strip()
            if not text.startswith("Page"):
                data["statement_info"]["statement_date"] = text

    # Sort code and account number
    for s in all_spans_p0:
        t = s["text"].strip()
        if re.match(r"^\d{2}-\d{2}-\d{2}$", t):
            data["account"]["sort_code"] = t
        elif re.match(r"^\d{8}$", t) and s["origin"][0] > 300:
            data["account"]["account_number"] = t

    # Customer Address
    # Name and address lines between y=100 and y=175, x < 250
    addr_spans = [s for s in all_spans_p0 if s["origin"][0] < 200 and 100 <= s["origin"][1] <= 175]
    addr_spans.sort(key=lambda s: s["origin"][1])
    if addr_spans:
        data["customer"]["name"] = addr_spans[0]["text"].strip()
        data["customer"]["address_lines"] = [s["text"].strip() for s in addr_spans[1:]]

    # Account Type & Period
    for s in all_spans_p0:
        if 175 <= s["origin"][1] <= 195:
            if s["origin"][0] < 150:
                data["account"]["account_type"] = s["text"].strip()
            elif "to" in s["text"]:
                m = re.match(r"(.+?)\s+to\s+(.+)", s["text"].strip())
                if m:
                    data["statement_info"]["period_from"] = m.group(1).strip()
                    data["statement_info"]["period_to"] = m.group(2).strip()

    # Summary
    for s in all_spans_p0:
        t = s["text"].strip()
        x, y = s["origin"][0], s["origin"][1]
        if 215 <= y <= 230:
            if "Balance on" in t:
                data["summary"]["balance_start_date"] = t.replace("Balance on", "").strip()
            elif t.startswith("£") and x > 400:
                data["summary"]["balance_start"] = t
            elif t.startswith("£") and x < 300:
                data["summary"]["money_in"] = t
        elif 230 < y <= 250:
            if "Balance on" in t:
                data["summary"]["balance_end_date"] = t.replace("Balance on", "").strip()
            elif t.startswith("£") and x > 400:
                data["summary"]["balance_end"] = t
            elif t.startswith("£") and x < 300:
                data["summary"]["money_out"] = t

    transactions = []
    for pno, page in enumerate(doc):
        td = page.get_text("dict")
        page_spans = []
        has_legend = False
        legend_y = 640.0

        for b in td["blocks"]:
            if "lines" in b:
                for l in b["lines"]:
                    for s in l["spans"]:
                        if s["size"] >= 1 and s["text"].strip():
                            if "Transaction types" in s["text"]:
                                has_legend = True
                                legend_y = min(legend_y, s["origin"][1])
                            page_spans.append(s)

        min_y = 320.0 if pno == 0 else 180.0
        max_y = (legend_y - 10.0) if has_legend else 725.0

        row_map: Dict[float, List[Dict[str, Any]]] = {}
        for s in page_spans:
            y = s["origin"][1]
            if min_y <= y <= max_y:
                if s["text"].strip() in ["Transaction types", "(Continued on next page)"] or "If you think" in s["text"]:
                    continue
                matched_y = None
                for ry in row_map:
                    if abs(ry - y) < 4.0:
                        matched_y = ry
                        break
                if matched_y is None:
                    matched_y = y
                    row_map[matched_y] = []
                row_map[matched_y].append(s)

        sorted_rows = sorted(row_map.keys())
        for ry in sorted_rows:
            spans = sorted(row_map[ry], key=lambda s: s["origin"][0])
            tx_dict = {
                "date": "",
                "description": "",
                "type": "",
                "money_in": "",
                "money_out": "",
                "balance": ""
            }
            desc_parts = []
            for s in spans:
                x = s["origin"][0]
                t = s["text"].strip()
                if x < 115.66:
                    tx_dict["date"] = t
                elif 115.66 <= x < 264.26:
                    desc_parts.append(t)
                elif 264.26 <= x < 303.37:
                    tx_dict["type"] = t
                elif 303.37 <= x < 381.58:
                    tx_dict["money_in"] = t
                elif 381.58 <= x < 459.79:
                    tx_dict["money_out"] = t
                elif x >= 459.79:
                    tx_dict["balance"] = t
            tx_dict["description"] = " ".join(desc_parts)
            # Only add if it looks like a genuine transaction row (has date and at least desc or balance)
            if tx_dict["date"] and (tx_dict["description"] or tx_dict["balance"]):
                transactions.append(tx_dict)

    data["transactions"] = transactions
    return data

if __name__ == "__main__":
    pdf_in = sys.argv[1] if len(sys.argv) > 1 else "samples/sample_lloyds.pdf"
    json_out = sys.argv[2] if len(sys.argv) > 2 else "sample_nov_2025.json"
    result = extract_statement_data(pdf_in)
    with open(json_out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)
    print(f"Extracted {len(result['transactions'])} transactions to {json_out}")
