"""Raster previews for browsers without an embedded PDF viewer."""
from io import BytesIO
import pymupdf
from flask import jsonify, request, send_file


def preview_response(data, page_number=None):
    with pymupdf.open(stream=data, filetype='pdf') as doc:
        if page_number is None:
            return jsonify(pages=len(doc))
        if page_number < 1 or page_number > len(doc):
            return jsonify(error='Страница не найдена.'), 404
        pix = doc[page_number - 1].get_pixmap(matrix=pymupdf.Matrix(1.4,1.4), alpha=False)
        return send_file(BytesIO(pix.tobytes('png')),mimetype='image/png')
