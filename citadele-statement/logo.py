"""
Citadele vector logo renderer.
Uses exact bezier paths and vector geometry extracted from original statement PDF.
"""
import pymupdf
import json
import os

_LOGO_CACHE = None

def _load_logo_data():
    global _LOGO_CACHE
    if _LOGO_CACHE is None:
        json_path = os.path.join(os.path.dirname(__file__), "logo_vector.json")
        with open(json_path, "r", encoding="utf-8") as f:
            _LOGO_CACHE = json.load(f)
    return _LOGO_CACHE

def draw_citadele_logo(page: pymupdf.Page):
    """
    Renders the exact Citadele vector logo on the given PyMuPDF page.
    """
    logo_data = _load_logo_data()
    shape = page.new_shape()
    for d in logo_data:
        for it in d.get("items", []):
            cmd = it["cmd"]
            if cmd == "re":
                shape.draw_rect(pymupdf.Rect(it["rects"][0]))
            elif cmd == "l":
                p1 = pymupdf.Point(it["pts"][0])
                p2 = pymupdf.Point(it["pts"][1])
                shape.draw_line(p1, p2)
            elif cmd == "c":
                p1 = pymupdf.Point(it["pts"][0])
                p2 = pymupdf.Point(it["pts"][1])
                p3 = pymupdf.Point(it["pts"][2])
                p4 = pymupdf.Point(it["pts"][3])
                shape.draw_bezier(p1, p2, p3, p4)
        shape.finish(fill=d.get("fill"), color=d.get("color"), width=d.get("width") or 0.0)
    shape.commit()
