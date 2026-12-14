"""PDF-рендеринг выписок вымышленных банков: семь стилей вёрстки.

Каждый `layout_style` из banks.py имеет собственную композицию: расположение шапки и
реквизитов, вид блока итогов, набор и порядок колонок, форматы дат/сумм. Общее для всех:
Unicode-шрифт DejaVu Sans и автоматический перенос таблицы с повтором заголовков.
"""
from datetime import date
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import Color, HexColor, black, white
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageTemplate, Paragraph, Spacer, Table,
                                TableStyle)

from banks import get_bank

FONTS = Path(__file__).parent / "fonts"
pdfmetrics.registerFont(TTFont("Body", FONTS / "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("Bold", FONTS / "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFontFamily("Body", normal="Body", bold="Bold", italic="Body", boldItalic="Bold")

W, H = A4
M = 40                      # поля
CONTENT_W = W - 2 * M
GREY = HexColor("#6b7280")
LIGHT = HexColor("#d1d5db")
HAIR = HexColor("#e5e7eb")
GREEN = HexColor("#15803d")
RED = HexColor("#b91c1c")


class Theme:
    def __init__(self, bank):
        palette = bank["palette"]
        self.primary = HexColor(palette["primary"])
        self.accent = HexColor(palette["accent"])
        self.header_bg = HexColor(palette["header_bg"])
        self.table_bg = HexColor(palette["table_bg"])
        self.text = HexColor(palette["text"])


# ---------------------------------------------------------------------------
# Форматирование
# ---------------------------------------------------------------------------

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def fmt_date(value, style):
    d = date.fromisoformat(value)
    return {
        "dots": d.strftime("%d.%m.%Y"), "iso": d.isoformat(), "slash": d.strftime("%d/%m/%Y"),
        "long": f"{d.day:02d} {MONTHS[d.month - 1]} {d.year}", "short": f"{d.day:02d} {MONTHS[d.month - 1]}",
        "short_year": f"{d.day:02d} {MONTHS[d.month - 1]} {d.strftime('%y')}",
        "us": f"{MONTHS[d.month - 1]} {d.day:02d}, {d.year}",
    }[style]


def fmt_money(value, mode="en", sign=False, symbol="", currency=""):
    """mode: en → 1,234.56; eu → 1 234,56. sign=True добавляет + / −."""
    amount = float(value)
    body = f"{abs(amount):,.2f}"
    if mode == "eu":
        body = body.replace(",", " ").replace(".", ",")
    prefix = ""
    if amount < 0:
        prefix = "−"
    elif sign and amount > 0:
        prefix = "+"
    text = f"{prefix}{symbol}{body}" if symbol else f"{prefix}{body}"
    return f"{text} {currency}".strip() if currency else text


def P(text, style):
    return Paragraph(text, style)


def style(name, font="Body", size=8, color=None, align=TA_LEFT, leading=None, **extra):
    return ParagraphStyle(name, fontName=font, fontSize=size, leading=leading or size * 1.35,
                          textColor=color or black, alignment=align, **extra)


# ---------------------------------------------------------------------------
# Общие элементы страницы: колонтитул и номер страницы
# ---------------------------------------------------------------------------

def _footer(canvas, doc, bank, theme):
    canvas.saveState()
    # Колонтитул.
    canvas.setStrokeColor(LIGHT)
    canvas.setLineWidth(0.5)
    canvas.line(M, 40, W - M, 40)
    canvas.setFillColor(theme.accent)
    canvas.rect(M, 27, 3, 9, stroke=0, fill=1)
    canvas.setFillColor(theme.text)
    canvas.setFont("Body", 6.5)
    canvas.setFillColor(GREY)
    canvas.drawString(M + 7, 19, f"{bank['legal_entity']} · Licence {bank['license_number']} (fictional) · "
                                  f"{bank['bank_address']} · BIC {bank['bic']}")
    canvas.setFont("Body", 7.5)
    canvas.setFillColor(theme.text)
    canvas.drawRightString(W - M, 29, f"Page {doc.page}")
    canvas.restoreState()


def _doc(st, bank, story, on_page, top, bottom=52):
    theme = Theme(bank)
    out = BytesIO()
    doc = BaseDocTemplate(out, pagesize=A4, title=f"{bank['name']} statement",
                          author=f"{bank['name']} (fictional bank)", subject="",
                          leftMargin=M, rightMargin=M, topMargin=top, bottomMargin=bottom)
    frame = Frame(M, bottom, CONTENT_W, H - top - bottom, leftPadding=0, rightPadding=0,
                  topPadding=0, bottomPadding=0, id="main")

    def before(canvas, d):
        on_page(canvas, d, st, bank, theme)

    def after(canvas, d):
        _footer(canvas, d, bank, theme)

    doc.addPageTemplates(PageTemplate(id="page", frames=[frame], onPage=before, onPageEnd=after))
    doc.build(story)
    return out.getvalue()


def _table(rows, widths, commands, repeat=1):
    table = Table(rows, colWidths=widths, repeatRows=repeat)
    table.setStyle(TableStyle(commands))
    return table


def _pad(top=3, bottom=4, left=4, right=4):
    return [("TOPPADDING", (0, 0), (-1, -1), top), ("BOTTOMPADDING", (0, 0), (-1, -1), bottom),
            ("LEFTPADDING", (0, 0), (-1, -1), left), ("RIGHTPADDING", (0, 0), (-1, -1), right)]


def _period(st, style_name):
    return f"{fmt_date(st['date_from'], style_name)} – {fmt_date(st['date_to'], style_name)}"


def _kv_rows(pairs, label_style, value_style):
    return [[P(label, label_style), P(escape(str(value)), value_style)] for label, value in pairs]


# ---------------------------------------------------------------------------
# 1. CLASSIC — Fablebank: строгая шапка-полоса, итоги в рамке справа, Withdrawn / Paid In
# ---------------------------------------------------------------------------

def _classic_page(canvas, doc, st, bank, theme):
    canvas.saveState()
    canvas.setFillColor(theme.header_bg)
    canvas.rect(0, H - 58, W, 58, stroke=0, fill=1)
    canvas.setFillColor(theme.accent)
    canvas.rect(0, H - 61, W, 3, stroke=0, fill=1)
    canvas.setFillColor(white)
    canvas.setFont("Bold", 19)
    canvas.drawString(M, H - 36, bank["name"])
    canvas.setFont("Body", 7.5)
    canvas.drawString(M, H - 49, bank["tagline"])
    canvas.drawRightString(W - M, H - 31, bank["statement_title"].upper())
    canvas.drawRightString(W - M, H - 43, f"Statement no. {st['statement_number']} · "
                                           f"{'continued' if doc.page > 1 else 'page 1'}")
    canvas.restoreState()


def _build_classic(st, bank):
    theme = Theme(bank)
    cur = st["currency"]
    label = style("l", size=7, color=GREY)
    val = style("v", size=8.5, color=theme.text)
    name = style("n", "Bold", 11, theme.text)
    cell = style("c", size=8, color=theme.text)
    num = style("num", size=8, color=theme.text, align=TA_RIGHT)
    head = style("h", "Bold", 7.5, white)
    head_r = style("hr", "Bold", 7.5, white, TA_RIGHT)

    left = [[P(escape(st["account_holder"]), name)], [P(escape(st["holder_address"]), val)], [Spacer(1, 6)],
            [P("Account (IBAN)", label)], [P(st["iban_pretty"], val)],
            [P("BIC", label)], [P(st["bic"], val)],
            [P("Statement period", label)], [P(_period(st, "dots"), val)]]
    left_t = Table(left, colWidths=[CONTENT_W * 0.52])
    left_t.setStyle(TableStyle(_pad(0.5, 0.5, 0, 0)))

    pairs = [("Opening balance", st["opening_balance"]), ("Paid in", st["paid_in"]),
             ("Withdrawn", st["withdrawn"]), ("Closing balance", st["closing_balance"])]
    box = [[P("STATEMENT SUMMARY", style("bh", "Bold", 7.5, white)), P(cur, style("bhr", "Bold", 7.5, white, TA_RIGHT))]]
    for i, (k, v) in enumerate(pairs):
        bold = i == len(pairs) - 1
        box.append([P(k, style("bk", "Bold" if bold else "Body", 8.5, theme.text)),
                    P(fmt_money(v, "eu"), style("bv", "Bold" if bold else "Body", 8.5 if not bold else 10, theme.text, TA_RIGHT))])
    box_t = _table(box, [CONTENT_W * 0.24, CONTENT_W * 0.18], [
        ("BACKGROUND", (0, 0), (-1, 0), theme.primary), ("BOX", (0, 0), (-1, -1), 0.8, theme.primary),
        ("LINEABOVE", (0, -1), (-1, -1), 0.8, theme.accent), ("BACKGROUND", (0, 1), (-1, -1), white),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), *_pad(5, 5, 7, 7)], repeat=0)

    top = Table([[left_t, "", box_t]], colWidths=[CONTENT_W * 0.52, CONTENT_W * 0.06, CONTENT_W * 0.42])
    top.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), *_pad(0, 0, 0, 0)]))

    rows = [[P("Date", head), P("Description", head), P("Withdrawn", head_r), P("Paid in", head_r), P("Balance", head_r)]]
    for t in st["transactions"]:
        amount = float(t["amount"])
        desc = f"<b>{escape(t['merchant'])}</b><br/><font color='#6b7280'>{escape(t['description'] or t['category'])}</font>"
        rows.append([P(fmt_date(t["date"], "dots"), cell), P(desc, cell),
                     P(fmt_money(-amount, "eu") if amount < 0 else "", num),
                     P(fmt_money(amount, "eu") if amount > 0 else "", num),
                     P(fmt_money(t["balance"], "eu"), num)])
    widths = [62, CONTENT_W - 62 - 82 * 3, 82, 82, 82]
    table = _table(rows, widths, [
        ("BACKGROUND", (0, 0), (-1, 0), theme.primary), ("LINEBELOW", (0, 1), (-1, -1), 0.4, HAIR),
        ("LINEBELOW", (0, 0), (-1, 0), 1.2, theme.accent), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), *_pad(4, 5, 5, 5)])

    story = [Spacer(1, 10), P(bank["statement_title"], style("t", "Bold", 15, theme.primary)),
             P(f"All amounts in {cur}. Generated {st['generated_at']}", style("sub", size=7.5, color=GREY)),
             Spacer(1, 12), top, Spacer(1, 16),
             P("Transactions", style("t2", "Bold", 10, theme.primary)), Spacer(1, 4), table]
    return _doc(st, bank, story, _classic_page, top=72)


# ---------------------------------------------------------------------------
# 2. NORDIC — Nordcrest: акцентная полоса, много воздуха, колонка времени HH:MM
# ---------------------------------------------------------------------------

def _nordic_page(canvas, doc, st, bank, theme):
    canvas.saveState()
    canvas.setFillColor(theme.accent)
    canvas.rect(0, H - 8, W, 8, stroke=0, fill=1)
    canvas.setFillColor(theme.primary)
    canvas.setFont("Bold", 10)
    canvas.drawString(M, H - 30, bank["name"].upper())
    canvas.setFillColor(GREY)
    canvas.setFont("Body", 7.5)
    canvas.drawRightString(W - M, H - 30, f"{bank['statement_title']}  ·  {_period(st, 'iso')}  ·  {doc.page}")
    canvas.restoreState()


def _build_nordic(st, bank):
    theme = Theme(bank)
    cur = st["currency"]
    label = style("l", size=6.5, color=GREY, spaceAfter=1)
    val = style("v", size=9, color=theme.text)
    cell = style("c", size=8.5, color=theme.text, leading=12)
    dim = style("d", size=8.5, color=GREY, leading=12)
    num = style("num", size=8.5, color=theme.text, align=TA_RIGHT, leading=12)
    head = style("h", size=6.5, color=GREY)
    head_r = style("hr", size=6.5, color=GREY, align=TA_RIGHT)

    title = P(bank["statement_title"], style("t", size=24, color=theme.primary, leading=28))
    period = P(_period(st, "iso"), style("p", "Bold", 11, theme.text))

    meta_pairs = [("ACCOUNT HOLDER", st["account_holder"]), ("ADDRESS", st["holder_address"]),
                  ("IBAN", st["iban_pretty"]), ("BIC", st["bic"]), ("CURRENCY", cur),
                  ("STATEMENT NO.", st["statement_number"])]
    meta_cells = [[P(k, label), P(escape(str(v)), val)] for k, v in meta_pairs]
    grid = [[Table([[c[0]], [c[1]]], colWidths=[CONTENT_W / 3 - 12]) for c in meta_cells[i:i + 3]] for i in range(0, 6, 3)]
    for row in grid:
        for t in row:
            t.setStyle(TableStyle(_pad(0, 0, 0, 0)))
    meta = Table(grid, colWidths=[CONTENT_W / 3] * 3)
    meta.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), *_pad(6, 6, 0, 8)]))

    pairs = [("OPENING", st["opening_balance"]), ("IN", st["paid_in"]), ("OUT", st["withdrawn"]), ("CLOSING", st["closing_balance"])]
    summary = _table([[P(k, label) for k, _ in pairs],
                      [P(fmt_money(v, "eu", currency=cur), style("sv", "Bold" if k == "CLOSING" else "Body", 13, theme.primary if k == "CLOSING" else theme.text)) for k, v in pairs]],
                     [CONTENT_W / 4] * 4, [("LINEABOVE", (0, 0), (-1, 0), 0.6, theme.primary),
                                           ("LINEBELOW", (0, -1), (-1, -1), 0.6, theme.primary), *_pad(8, 10, 0, 6)], repeat=0)

    rows = [[P("DATE", head), P("TIME", head), P("DESCRIPTION", head), P("AMOUNT", head_r), P("BALANCE", head_r)]]
    for t in st["transactions"]:
        amount = float(t["amount"])
        rows.append([P(fmt_date(t["date"], "iso"), cell), P(t["time"], dim),
                     P(f"{escape(t['merchant'])}<br/><font size='7' color='#6b7280'>{escape(t['category'])}</font>", cell),
                     P(fmt_money(amount, "eu", sign=True), style("a", "Body", 8.5, theme.accent if amount > 0 else theme.text, TA_RIGHT, 12)),
                     P(fmt_money(t["balance"], "eu"), num)])
    widths = [72, 42, CONTENT_W - 72 - 42 - 95 * 2, 95, 95]
    table = _table(rows, widths, [("LINEBELOW", (0, 0), (-1, 0), 0.6, theme.primary),
                                  ("LINEBELOW", (0, 1), (-1, -1), 0.3, HAIR), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                  *_pad(7, 7, 0, 6)])
    story = [Spacer(1, 22), title, Spacer(1, 4), period, Spacer(1, 26), meta, Spacer(1, 26), summary,
             Spacer(1, 30), table]
    return _doc(st, bank, story, _nordic_page, top=46)


# ---------------------------------------------------------------------------
# 3. PRIVATE — Velvet Ledger: графит/бордо, двухколоночная сводка реквизитов, акцентный остаток
# ---------------------------------------------------------------------------

def _private_page(canvas, doc, st, bank, theme):
    canvas.saveState()
    canvas.setFillColor(theme.header_bg)
    canvas.rect(0, H - 74, W, 74, stroke=0, fill=1)
    canvas.setFillColor(theme.accent)
    canvas.rect(0, H - 78, W, 4, stroke=0, fill=1)
    canvas.setFillColor(white)
    canvas.setFont("Bold", 21)
    canvas.drawCentredString(W / 2, H - 40, bank["name"])
    canvas.setFillColor(HexColor("#cfc8cc"))
    canvas.setFont("Body", 7.5)
    canvas.drawCentredString(W / 2, H - 56, bank["tagline"].upper().replace("", " ").strip())
    canvas.setFont("Body", 7)
    canvas.drawRightString(W - M, H - 66, f"Page {doc.page}")
    canvas.drawString(M, H - 66, bank["legal_entity"])
    canvas.restoreState()


def _build_private(st, bank):
    theme = Theme(bank)
    cur = st["currency"]
    label = style("l", size=7, color=GREY)
    val = style("v", size=8.5, color=theme.text)
    cell = style("c", size=8, color=theme.text)
    num = style("num", size=8, color=theme.text, align=TA_RIGHT)
    head = style("h", "Bold", 7.5, theme.accent)
    head_r = style("hr", "Bold", 7.5, theme.accent, TA_RIGHT)

    pairs = [("Account holder", st["account_holder"]), ("IBAN", st["iban_pretty"]),
             ("Address", st["holder_address"]), ("BIC", st["bic"]),
             ("Statement period", _period(st, "long")), ("Currency", cur),
             ("Statement no.", st["statement_number"]), ("Issued", st["generated_at"])]
    details = []
    for i in range(0, len(pairs), 2):
        (k1, v1), (k2, v2) = pairs[i], pairs[i + 1]
        details.append([P(k1, label), P(escape(str(v1)), val), P(k2, label), P(escape(str(v2)), val)])
    details_t = _table(details, [CONTENT_W * 0.17, CONTENT_W * 0.33, CONTENT_W * 0.17, CONTENT_W * 0.33],
                       [("LINEBELOW", (0, 0), (-1, -1), 0.3, HAIR), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ("LINEABOVE", (0, 0), (-1, 0), 0.8, theme.accent), *_pad(5, 5, 0, 6)], repeat=0)

    small = " &nbsp;·&nbsp; ".join(f"{k} <b>{fmt_money(v, 'en')}</b>" for k, v in [
        ("Opening", st["opening_balance"]), ("Credits", st["paid_in"]), ("Debits", st["withdrawn"])])
    balance_block = _table([[P(small, style("s", size=8.5, color=theme.text)),
                             Table([[P("CLOSING BALANCE", style("cb", "Bold", 7, GREY, TA_RIGHT))],
                                    [P(fmt_money(st["closing_balance"], "en", currency=cur), style("cbv", "Bold", 22, theme.accent, TA_RIGHT, 26))]],
                                   colWidths=[CONTENT_W * 0.4])]],
                           [CONTENT_W * 0.6, CONTENT_W * 0.4], [("VALIGN", (0, 0), (-1, -1), "BOTTOM"), *_pad(0, 0, 0, 0)], repeat=0)

    rows = [[P("Date", head), P("Description", head), P("Category", head), P("Amount", head_r), P("Balance", head_r)]]
    for t in st["transactions"]:
        amount = float(t["amount"])
        rows.append([P(fmt_date(t["date"], "long"), cell), P(f"{escape(t['merchant'])}<br/><font size='7' color='#6b7280'>{escape(t['description'])}</font>", cell),
                     P(escape(t["category"]), cell), P(fmt_money(amount, "en", sign=True), num), P(fmt_money(t["balance"], "en"), num)])
    widths = [74, CONTENT_W - 74 - 80 - 86 * 2, 80, 86, 86]
    table = _table(rows, widths, [("LINEBELOW", (0, 0), (-1, 0), 1, theme.accent),
                                  ("ROWBACKGROUNDS", (0, 1), (-1, -1), [white, theme.table_bg]),
                                  ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), *_pad(5, 5, 4, 4)])
    story = [Spacer(1, 14), P(bank["statement_title"], style("t", size=15, color=theme.text)),
             Spacer(1, 12), details_t, Spacer(1, 18), balance_block, Spacer(1, 20), table]
    return _doc(st, bank, story, _private_page, top=90)


# ---------------------------------------------------------------------------
# 4. COMMERCIAL — Amberline Trust: сетка с границами, IBAN/BIC в шапке, Debit / Credit
# ---------------------------------------------------------------------------

def _commercial_page(canvas, doc, st, bank, theme):
    canvas.saveState()
    canvas.setFillColor(theme.header_bg)
    canvas.rect(0, H - 70, W, 70, stroke=0, fill=1)
    canvas.setFillColor(theme.primary)
    canvas.setFont("Bold", 17)
    canvas.drawString(M, H - 34, bank["name"])
    canvas.setFont("Body", 7)
    canvas.setFillColor(GREY)
    canvas.drawString(M, H - 46, bank["legal_entity"])
    canvas.drawString(M, H - 56, bank["bank_address"])
    canvas.setFillColor(theme.text)
    canvas.setFont("Bold", 7.5)
    canvas.drawRightString(W - M, H - 26, bank["statement_title"].upper())
    canvas.setFont("Body", 7.5)
    canvas.drawRightString(W - M, H - 38, f"IBAN  {st['iban_pretty']}")
    canvas.drawRightString(W - M, H - 48, f"BIC  {st['bic']}    Currency  {st['currency']}")
    canvas.drawRightString(W - M, H - 58, f"Statement {st['statement_number']}  ·  Sheet {doc.page}")
    canvas.setStrokeColor(theme.accent)
    canvas.setLineWidth(2)
    canvas.line(0, H - 70, W, H - 70)
    canvas.restoreState()


def _build_commercial(st, bank):
    theme = Theme(bank)
    border = HexColor("#b89a6a")
    label = style("l", size=7, color=GREY)
    val = style("v", size=8.5, color=theme.text)
    cell = style("c", size=7.8, color=theme.text)
    num = style("num", size=7.8, color=theme.text, align=TA_RIGHT)
    head = style("h", "Bold", 7.5, theme.primary)
    head_r = style("hr", "Bold", 7.5, theme.primary, TA_RIGHT)

    holder = _table([[P("Account holder", label), P(escape(st["account_holder"]), val)],
                     [P("Address", label), P(escape(st["holder_address"]), val)],
                     [P("Period", label), P(_period(st, "slash"), val)],
                     [P("Country", label), P(f"{st['country_name']} ({st['country']})", val)]],
                    [70, CONTENT_W * 0.5 - 70], [("GRID", (0, 0), (-1, -1), 0.5, border), *_pad(3, 3, 5, 5)], repeat=0)

    pairs = [("Opening", st["opening_balance"]), ("Paid In", st["paid_in"]), ("Paid Out", st["withdrawn"]), ("Closing", st["closing_balance"])]
    summary = _table([[P(k, style("sk", "Bold", 7, theme.primary, TA_CENTER)) for k, _ in pairs],
                      [P(fmt_money(v, "en"), style("sv", "Bold", 10, theme.text, TA_CENTER)) for _, v in pairs]],
                     [CONTENT_W * 0.46 / 4] * 4, [("GRID", (0, 0), (-1, -1), 0.5, border),
                                                  ("BACKGROUND", (0, 0), (-1, 0), theme.header_bg), *_pad(4, 5, 3, 3)], repeat=0)
    top = Table([[holder, "", summary]], colWidths=[CONTENT_W * 0.5, CONTENT_W * 0.04, CONTENT_W * 0.46])
    top.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), *_pad(0, 0, 0, 0)]))

    rows = [[P("Date", head), P("Ref", head), P("Details", head), P("Debit", head_r), P("Credit", head_r), P("Balance", head_r)]]
    for t in st["transactions"]:
        amount = float(t["amount"])
        rows.append([P(fmt_date(t["date"], "slash"), cell), P(f"TRX-{t['seq']:04d}", cell),
                     P(f"{escape(t['merchant'])} — {escape(t['description'] or t['category'])}", cell),
                     P(fmt_money(-amount, "en") if amount < 0 else "", num),
                     P(fmt_money(amount, "en") if amount > 0 else "", num), P(fmt_money(t["balance"], "en"), num)])
    widths = [58, 54, CONTENT_W - 58 - 54 - 76 * 3, 76, 76, 76]
    table = _table(rows, widths, [("GRID", (0, 0), (-1, -1), 0.5, border), ("BACKGROUND", (0, 0), (-1, 0), theme.header_bg),
                                  ("ROWBACKGROUNDS", (0, 1), (-1, -1), [white, theme.table_bg]),
                                  ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), *_pad(3, 3, 4, 4)])
    story = [Spacer(1, 12), top, Spacer(1, 14),
             P(f"Transaction schedule · {len(st['transactions'])} entries · amounts in {st['currency']}", style("t2", "Bold", 8.5, theme.primary)),
             Spacer(1, 4), table]
    return _doc(st, bank, story, _commercial_page, top=84)


# ---------------------------------------------------------------------------
# 5. NEOBANK — MetroPay Demo: карточки итогов сверху, компактные строки с категорией и временем
# ---------------------------------------------------------------------------

def _neobank_page(canvas, doc, st, bank, theme):
    canvas.saveState()
    canvas.setFillColor(theme.primary)
    canvas.roundRect(M, H - 44, 22, 22, 6, stroke=0, fill=1)
    canvas.setFillColor(theme.accent)
    canvas.circle(M + 15, H - 29, 4, stroke=0, fill=1)
    canvas.setFillColor(theme.primary)
    canvas.setFont("Bold", 15)
    canvas.drawString(M + 30, H - 39, bank["name"])
    canvas.setFillColor(GREY)
    canvas.setFont("Body", 7.5)
    canvas.drawRightString(W - M, H - 30, _period(st, "short"))
    canvas.drawRightString(W - M, H - 41, f"Statement {st['statement_number']} · page {doc.page}")
    canvas.restoreState()


def _build_neobank(st, bank):
    theme = Theme(bank)
    cur = st["currency"]
    cell = style("c", size=8.5, color=theme.text, leading=11)
    small = style("s", size=7, color=GREY, leading=9)
    head = style("h", size=7, color=GREY)
    head_r = style("hr", size=7, color=GREY, align=TA_RIGHT)

    def card(label, value, dark=False):
        bg = theme.primary if dark else theme.table_bg
        fg = white if dark else theme.text
        t = Table([[P(label.upper(), style("cl", "Bold", 7, HexColor("#ddd6fe") if dark else GREY))],
                   [P(fmt_money(value, "en", currency=cur), style("cv", "Bold", 15, fg, leading=18))]],
                  colWidths=[CONTENT_W * 0.31])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg), ("ROUNDEDCORNERS", [8, 8, 8, 8]), *_pad(10, 12, 12, 12)]))
        return t

    cards = Table([[card("Money in", st["paid_in"]), card("Money out", st["withdrawn"]), card("Closing balance", st["closing_balance"], dark=True)]],
                  colWidths=[CONTENT_W / 3] * 3)
    cards.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (0, 0), (-1, -1), "CENTER"), *_pad(0, 0, 0, 0)]))

    meta = P(f"<b>{escape(st['account_holder'])}</b> · {escape(st['holder_address'])}<br/>"
             f"IBAN {st['iban_pretty']} · BIC {st['bic']} · Opening balance {fmt_money(st['opening_balance'], 'en', currency=cur)}",
             style("m", size=8, color=GREY, leading=11))

    rows = [[P("WHEN", head), P("MERCHANT", head), P("AMOUNT", head_r), P("BALANCE", head_r)]]
    for t in st["transactions"]:
        amount = float(t["amount"])
        rows.append([P(f"{fmt_date(t['date'], 'short')}<br/><font size='7' color='#6b7280'>{t['time']}</font>", cell),
                     P(f"<b>{escape(t['merchant'])}</b><br/><font size='7' color='#6b7280'>{escape(t['category'])}</font>", cell),
                     P(fmt_money(amount, "en", sign=True), style("a", "Bold", 8.5, GREEN if amount > 0 else theme.text, TA_RIGHT, 11)),
                     P(fmt_money(t["balance"], "en"), style("b", size=8.5, color=GREY, align=TA_RIGHT, leading=11))])
    widths = [60, CONTENT_W - 60 - 90 * 2, 90, 90]
    table = _table(rows, widths, [("LINEBELOW", (0, 0), (-1, -1), 0.4, HAIR), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), *_pad(5, 5, 2, 2)])
    story = [Spacer(1, 16), P(bank["statement_title"], style("t", "Bold", 22, theme.text)), Spacer(1, 4), meta,
             Spacer(1, 14), cards, Spacer(1, 18), P("Activity", style("t2", "Bold", 10, theme.primary)), Spacer(1, 2), table]
    return _doc(st, bank, story, _neobank_page, top=58)


# ---------------------------------------------------------------------------
# 6. INTERNATIONAL — Kestrel Clearing: адрес слева, сводка справа, Time / Paid Out / Paid In
# ---------------------------------------------------------------------------

def _international_page(canvas, doc, st, bank, theme):
    canvas.saveState()
    canvas.setFillColor(theme.primary)
    canvas.setFont("Bold", 18)
    canvas.drawString(M, H - 36, bank["name"])
    canvas.setStrokeColor(theme.primary)
    canvas.setLineWidth(1.2)
    canvas.line(M, H - 44, W - M, H - 44)
    canvas.setFillColor(GREY)
    canvas.setFont("Body", 7.5)
    canvas.drawRightString(W - M, H - 28, f"{bank['statement_title']} · {_period(st, 'short_year')}")
    canvas.drawRightString(W - M, H - 38, f"Page {doc.page}")
    canvas.restoreState()


def _build_international(st, bank):
    theme = Theme(bank)
    cur = st["currency"]
    val = style("v", size=9, color=theme.text, leading=12)
    cell = style("c", size=7.8, color=theme.text)
    num = style("num", size=7.8, color=theme.text, align=TA_RIGHT)
    head = style("h", "Bold", 7.5, theme.primary)
    head_r = style("hr", "Bold", 7.5, theme.primary, TA_RIGHT)

    address = P(f"<b>{escape(st['account_holder'])}</b><br/>" + "<br/>".join(escape(part.strip()) for part in st["holder_address"].split(",")), val)
    pairs = [("Account number", st["iban_pretty"]), ("BIC", st["bic"]), ("Currency", cur),
             ("Statement date", fmt_date(st["date_to"], "short_year")), ("Opening balance", fmt_money(st["opening_balance"], "en")),
             ("Paid in", fmt_money(st["paid_in"], "en")), ("Paid out", fmt_money(st["withdrawn"], "en")),
             ("Closing balance", fmt_money(st["closing_balance"], "en"))]
    box_rows = [[P("Account summary", style("bh", "Bold", 8, white)), ""]]
    for k, v in pairs:
        bold = k == "Closing balance"
        box_rows.append([P(k, style("bk", "Bold" if bold else "Body", 7.8, theme.text)), P(escape(str(v)), style("bv", "Bold" if bold else "Body", 7.8, theme.text, TA_RIGHT))])
    box = _table(box_rows, [CONTENT_W * 0.17, CONTENT_W * 0.27], [
        ("SPAN", (0, 0), (-1, 0)), ("BACKGROUND", (0, 0), (-1, 0), theme.primary), ("BOX", (0, 0), (-1, -1), 0.6, theme.primary),
        ("LINEBELOW", (0, 1), (-1, -2), 0.3, HAIR), ("BACKGROUND", (0, -1), (-1, -1), theme.table_bg), *_pad(3.5, 3.5, 6, 6)], repeat=0)
    top = Table([[address, "", box]], colWidths=[CONTENT_W * 0.5, CONTENT_W * 0.06, CONTENT_W * 0.44])
    top.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), *_pad(0, 0, 0, 0)]))

    rows = [[P("Date", head), P("Time", head), P("Merchant &amp; Details", head), P("Paid Out", head_r), P("Paid In", head_r), P("Balance", head_r)]]
    for t in st["transactions"]:
        amount = float(t["amount"])
        rows.append([P(fmt_date(t["date"], "short_year"), cell), P(t["time"], cell),
                     P(f"<b>{escape(t['merchant'])}</b> <font color='#6b7280'>{escape(t['description'] or t['category'])}</font>", cell),
                     P(fmt_money(-amount, "en") if amount < 0 else "", num), P(fmt_money(amount, "en") if amount > 0 else "", num),
                     P(fmt_money(t["balance"], "en"), num)])
    widths = [60, 36, CONTENT_W - 60 - 36 - 74 * 3, 74, 74, 74]
    table = _table(rows, widths, [("BACKGROUND", (0, 0), (-1, 0), theme.table_bg), ("LINEBELOW", (0, 0), (-1, 0), 0.8, theme.primary),
                                  ("LINEBELOW", (0, 1), (-1, -1), 0.3, HAIR), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), *_pad(4, 4, 4, 4)])
    story = [Spacer(1, 14), top, Spacer(1, 18), P("Your transactions", style("t2", "Bold", 11, theme.primary)),
             P(f"{_period(st, 'long')} · amounts in {cur}", style("sub", size=7.5, color=GREY)), Spacer(1, 6), table]
    return _doc(st, bank, story, _international_page, top=60)


# ---------------------------------------------------------------------------
# 7. FINTECH — Solstice Digital: монохромная сетка, бирюзовый акцент, выделенный блок периода
# ---------------------------------------------------------------------------

def _fintech_page(canvas, doc, st, bank, theme):
    canvas.saveState()
    canvas.setFillColor(theme.header_bg)
    canvas.rect(0, H - 40, W, 40, stroke=0, fill=1)
    canvas.setFillColor(theme.accent)
    canvas.rect(M, H - 30, 14, 14, stroke=0, fill=1)
    canvas.rect(0, H - 42, W, 2, stroke=0, fill=1)
    canvas.setFillColor(white)
    canvas.setFont("Bold", 13)
    canvas.drawRightString(W - M, H - 27, bank["name"])
    canvas.setFont("Body", 7)
    canvas.setFillColor(HexColor("#9ca3af"))
    canvas.drawString(M + 20, H - 26, f"{bank['statement_title'].upper()}  /  {st['statement_number']}  /  {doc.page:02d}")
    canvas.restoreState()


def _build_fintech(st, bank):
    theme = Theme(bank)
    cur = st["currency"]
    mono_grey = HexColor("#d1d5db")
    label = style("l", size=6.5, color=GREY)
    val = style("v", size=8.5, color=theme.text)
    cell = style("c", size=7.8, color=theme.text)
    num = style("num", size=7.8, color=theme.text, align=TA_RIGHT)
    head = style("h", "Bold", 7, white)
    head_r = style("hr", "Bold", 7, white, TA_RIGHT)

    period_block = _table([[P("STATEMENT PERIOD", style("pb", "Bold", 7, HexColor("#ccfbf1"))),
                            P(_period(st, "us"), style("pv", "Bold", 13, white, TA_RIGHT))]],
                          [CONTENT_W * 0.35, CONTENT_W * 0.65], [("BACKGROUND", (0, 0), (-1, -1), theme.accent),
                                                                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), *_pad(9, 9, 12, 12)], repeat=0)
    pairs = [("HOLDER", st["account_holder"]), ("ADDRESS", st["holder_address"]), ("IBAN", st["iban_pretty"]),
             ("BIC", st["bic"]), ("CURRENCY", cur), ("ISSUED", st["generated_at"])]
    meta = _table([[P(k, label) for k, _ in pairs[:3]], [P(escape(str(v)), val) for _, v in pairs[:3]],
                   [P(k, label) for k, _ in pairs[3:]], [P(escape(str(v)), val) for _, v in pairs[3:]]],
                  [CONTENT_W / 3] * 3, [("GRID", (0, 0), (-1, -1), 0.4, mono_grey), ("TOPPADDING", (0, 0), (-1, -1), 3),
                                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("LEFTPADDING", (0, 0), (-1, -1), 6),
                                        ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("LINEBELOW", (0, 0), (-1, 0), 0, white),
                                        ("LINEBELOW", (0, 2), (-1, 2), 0, white)], repeat=0)
    totals = [("OPENING", st["opening_balance"]), ("CREDITS", st["paid_in"]), ("DEBITS", st["withdrawn"]), ("CLOSING", st["closing_balance"])]
    summary = _table([[P(k, label) for k, _ in totals],
                      [P(fmt_money(v, "en", currency=cur), style("sv", "Bold", 11, theme.accent if k == "CLOSING" else theme.text)) for k, v in totals]],
                     [CONTENT_W / 4] * 4, [("LINEABOVE", (0, 0), (-1, 0), 1.2, theme.primary), ("LINEBELOW", (0, -1), (-1, -1), 0.4, mono_grey), *_pad(6, 8, 0, 6)], repeat=0)

    rows = [[P("DATE", head), P("DESCRIPTION", head), P("CATEGORY", head), P("AMOUNT", head_r), P("BALANCE", head_r)]]
    for t in st["transactions"]:
        amount = float(t["amount"])
        rows.append([P(fmt_date(t["date"], "us"), cell), P(f"{escape(t['merchant'])} <font color='#6b7280'>{escape(t['description'])}</font>", cell),
                     P(escape(t["category"]).upper(), style("cat", size=6.5, color=GREY)),
                     P(fmt_money(amount, "en", sign=True, currency=cur), style("a", "Bold" if amount > 0 else "Body", 7.8, theme.accent if amount > 0 else theme.text, TA_RIGHT)),
                     P(fmt_money(t["balance"], "en"), num)])
    widths = [78, CONTENT_W - 78 - 70 - 92 - 80, 70, 92, 80]
    table = _table(rows, widths, [("BACKGROUND", (0, 0), (-1, 0), theme.primary), ("GRID", (0, 0), (-1, -1), 0.35, mono_grey),
                                  ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), *_pad(4, 4, 5, 5)])
    story = [Spacer(1, 14), period_block, Spacer(1, 12), meta, Spacer(1, 14), summary, Spacer(1, 16), table]
    return _doc(st, bank, story, _fintech_page, top=56)


BUILDERS = {
    "classic": _build_classic, "nordic": _build_nordic, "private": _build_private, "commercial": _build_commercial,
    "neobank": _build_neobank, "international": _build_international, "fintech": _build_fintech,
}


def render(statement, bank=None):
    """PDF-байты выписки. Банк берётся из statement['bank'] или передаётся явно."""
    bank = bank or get_bank((statement.get("bank") or {}).get("id")) or get_bank(statement.get("bank_id"))
    if not bank:
        raise ValueError("Неизвестный банк для рендеринга.")
    builder = BUILDERS.get(bank["layout_style"], _build_classic)
    return builder(statement, bank)
