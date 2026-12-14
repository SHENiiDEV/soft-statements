"""Text-line editing of a PDF copy, independent of the originating bank engine."""
import hashlib
from pathlib import Path
import re

import pymupdf

pymupdf.TOOLS.set_small_glyph_heights(True)
FONTS = Path(__file__).parent / 'fonts'


class EditError(ValueError):
    pass


def lines_on_page(page):
    lines = []
    for block in page.get_text('dict')['blocks']:
        for line in block.get('lines', []):
            spans = [s for s in line['spans'] if s['text']]
            pieces = []
            previous = None
            for span in spans:
                value = span['text']
                if previous and pieces and not pieces[-1][-1:].isspace() and not value[:1].isspace():
                    if span['bbox'][0] - previous['bbox'][2] > min(span['size'],previous['size']) * .2:
                        pieces.append(' ')
                pieces.append(value)
                previous = span
            text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '\ufffd', ''.join(pieces))
            if not text.strip():
                continue
            lines.append(dict(id=str(len(lines)), text=text, bbox=list(line['bbox']),
                              spans=spans, direction=line['dir']))
    lines.sort(key=lambda line: (round(line['bbox'][1],1),line['bbox'][0]))
    for index,line in enumerate(lines): line['id'] = str(index)
    return lines


def page_data(data, number):
    with pymupdf.open(stream=data, filetype='pdf') as doc:
        if number < 1 or number > len(doc):
            raise EditError('Страница не найдена.')
        page = doc[number - 1]
        if page.rotation:
            page.remove_rotation()
        lines = lines_on_page(page)
        return dict(page=number, pages=len(doc), width=page.rect.width, height=page.rect.height,
                    lines=[dict(id=l['id'], text=l['text'], bbox=l['bbox'],
                                editable=l['direction'][0] > .99 and abs(l['direction'][1]) < .01) for l in lines])


def _font(doc, page, span, text):
    """Reuse a complete embedded font when it covers the replacement characters."""
    normalize = lambda s: re.sub(r'[^a-z0-9]', '', s.split('+')[-1].lower())
    for entry in page.get_fonts(full=True):
        if normalize(entry[3]) != normalize(span['font']):
            continue
        try:
            blob = doc.extract_font(entry[0])[3]
            font = pymupdf.Font(fontbuffer=blob) if blob else None
            if font and all(ch.isspace() or font.has_glyph(ord(ch)) for ch in text):
                name = 'Edit' + hashlib.sha256(blob).hexdigest()[:12]
                return font, name
        except (ValueError, RuntimeError):
            continue
    bold = any(k in span['font'].lower() for k in ('bold','heavy','black','demi'))
    path = FONTS / ('DejaVuSans-Bold.ttf' if bold else 'DejaVuSans.ttf')
    name = 'EditBold' if bold else 'EditRegular'
    return pymupdf.Font(fontfile=str(path)), name


def edit_page(data, number, edits):
    if not isinstance(edits, list) or not edits or len(edits) > 500:
        raise EditError('Передайте от 1 до 500 изменённых строк.')
    with pymupdf.open(stream=data, filetype='pdf') as doc:
        if not isinstance(number, int) or isinstance(number, bool) or not 1 <= number <= len(doc):
            raise EditError('Страница не найдена.')
        page = doc[number - 1]
        if page.rotation:
            page.remove_rotation()
        lines = lines_on_page(page)
        by_id = {l['id']: l for l in lines}
        replacements, seen = [], set()
        for edit in edits:
            if not isinstance(edit, dict) or not isinstance(edit.get('text'), str):
                raise EditError('Укажите текст каждой изменённой строки.')
            key = edit.get('id')
            if not isinstance(key, str) or key not in by_id or key in seen:
                raise EditError('Строка не найдена или указана дважды. Обновите страницу документа.')
            seen.add(key)
            line, text = by_id[key], edit['text']
            if len(text) > 2000 or any(ord(ch) < 32 for ch in text):
                raise EditError('Не больше 2000 символов в строке, без переносов и управляющих символов.')
            if text == line['text']:
                continue
            if line['direction'][0] < .99 or abs(line['direction'][1]) > .01:
                raise EditError('Поворот этой строки не поддерживается редактором.')
            box = pymupdf.Rect(line['bbox'])
            span = max(line['spans'], key=lambda s: len(s['text']))
            # Grow text into available whitespace without crossing the next column.
            right = page.rect.width - 18
            for other in lines:
                r = pymupdf.Rect(other['bbox'])
                if r.x0 >= box.x1 - .5 and r.x0 > box.x0 and min(r.y1, box.y1) > max(r.y0, box.y0):
                    right = min(right, r.x0 - 3)
            align_right = bool(re.fullmatch(r'[\s\d.,+−\-£€$%()]+', line['text']))
            left = 18
            for other in lines:
                r = pymupdf.Rect(other['bbox'])
                if r.x1 <= box.x0 + .5 and r.x0 < box.x0 and min(r.y1, box.y1) > max(r.y0, box.y0):
                    left = max(left,r.x1+3)
            available = max(box.width,box.x1-left if align_right else right-box.x0)
            size = span['size']
            if text:
                font, fontname = _font(doc, page, span, text)
                width = font.text_length(text, fontsize=size)
                if width > available:
                    size *= available / width
                if size < max(3.5, span['size'] * .55):
                    raise EditError(f'Строка {int(key)+1}: текст слишком длинный. Сократите его.')
                x = box.x1 - font.text_length(text, fontsize=size) if align_right else box.x0
                baseline = span['origin'][1]
                color = pymupdf.sRGB_to_pdf(span['color'])
                replacements.append((x, baseline, text, size, fontname, color, font.buffer))
            # Only remove characters; preserve lines, fills, logos and other graphics.
            page.add_redact_annot(box, fill=False, cross_out=False)
        if seen and not replacements and not any(e['text'] != by_id[e['id']]['text'] for e in edits):
            return data
        page.apply_redactions(images=0, graphics=0)
        for x, y, text, size, name, color, fontbuffer in replacements:
            page.insert_font(fontname=name, fontbuffer=fontbuffer)
            page.insert_text((x,y), text, fontsize=size, fontname=name, color=color, overlay=True)
        return doc.tobytes(garbage=4, deflate=True)


def register_editor(app, login_required, statements, remember):
    from flask import jsonify, request
    from copy import deepcopy
    from threading import RLock
    import uuid
    from banks import get_bank
    from native_banks import sample_path
    from native_render import render_native

    lock = RLock()

    def snapshot(st, number=1):
        return dict(id=st['id'], bank_name=st['bank']['name'], revision=st['_editor_revision'],
                    can_undo=bool(st['_editor_history']), pdf_url=f"/api/statements/{st['id']}.pdf",
                    **page_data(st['_pdf'],number))

    @app.errorhandler(EditError)
    def editor_error(error):
        return jsonify(error=str(error)), 400

    @app.post('/api/pdf-editor')
    @login_required
    def create_pdf_editor():
        data = request.get_json(silent=True)
        if not isinstance(data,dict):
            raise EditError('Выберите выписку для редактирования.')
        if data.get('statement_id') and not isinstance(data['statement_id'],str):
            raise EditError('Некорректный идентификатор выписки.')
        if not data.get('statement_id') and (not isinstance(data.get('bank_id'),str) or not isinstance(data.get('sample_id'),str)):
            raise EditError('Выберите PDF-пример или создайте выписку.')
        with lock:
            if data.get('statement_id'):
                source = statements.get(data['statement_id'])
                if not source:
                    return jsonify(error='Выписка не найдена. Создайте её заново.'),404
                if source.get('_pdf_editor'):
                    return jsonify(snapshot(source))
                pdf = source.get('_pdf') or render_native(source)
                base = {k:deepcopy(v) for k,v in source.items() if not k.startswith('_')}
            else:
                bank = get_bank(data.get('bank_id'))
                try:
                    path = sample_path(data.get('bank_id'),data.get('sample_id'))
                except ValueError as error:
                    raise EditError(str(error)) from error
                if not bank or path.suffix.lower() != '.pdf':
                    raise EditError('Выберите PDF-пример или создайте выписку.')
                pdf = path.read_bytes()
                base = dict(bank=bank,date_from='edited',date_to='sample')
            base.update(id=uuid.uuid4().hex, pdf_edited=True, _pdf=pdf, _pdf_editor=True,
                        _editor_revision=0, _editor_history=[])
            result = snapshot(base)
            remember(base)
            return jsonify(result),201

    @app.get('/api/pdf-editor/<editor_id>')
    @login_required
    def get_pdf_editor(editor_id):
        st = statements.get(editor_id)
        if not st or not st.get('_pdf_editor'):
            return jsonify(error='Документ не найден. Откройте редактор заново.'),404
        number = request.args.get('page',default=1,type=int)
        with lock:
            return jsonify(snapshot(st,number))

    @app.post('/api/pdf-editor/<editor_id>/apply')
    @login_required
    def apply_pdf_editor(editor_id):
        data = request.get_json(silent=True)
        if not isinstance(data,dict):
            raise EditError('Передайте изменения документа.')
        with lock:
            st = statements.get(editor_id)
            if not st or not st.get('_pdf_editor'):
                return jsonify(error='Документ не найден.'),404
            if type(data.get('revision')) is not int or data['revision'] != st['_editor_revision']:
                return jsonify(error='Документ уже изменён. Откройте его заново перед сохранением.'),409
            if data.get('undo') is True:
                if not st['_editor_history']:
                    raise EditError('Нет изменений для отмены.')
                st['_pdf'] = st['_editor_history'].pop()
                number = 1
            else:
                number = data.get('page')
                pdf = edit_page(st['_pdf'],number,data.get('edits'))
                if pdf != st['_pdf']:
                    st['_editor_history'].append(st['_pdf'])
                    st['_editor_history'] = st['_editor_history'][-8:]
                    st['_pdf'] = pdf
            expected = st['_editor_revision']
            st['_editor_revision'] += 1
            if hasattr(statements,'save_if_revision'):
                if not statements.save_if_revision(editor_id,st,expected):
                    return jsonify(error='Документ уже изменён. Откройте его заново.'),409
            else:
                statements[editor_id] = st
            return jsonify(snapshot(st,number))
