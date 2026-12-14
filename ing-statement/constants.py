"""
Constants and geometry for ING Bank Romania Statement reverse-engineering.
Points (pt) system: 1 pt = 1/72 inch, A4 = 595.28 x 841.88 pt.
"""

# Page Geometry
PAGE_WIDTH = 595.28
PAGE_HEIGHT = 841.88

# Margins
LEFT_MARGIN = 28.35
RIGHT_MARGIN = 566.92
TABLE_WIDTH = RIGHT_MARGIN - LEFT_MARGIN  # 538.57 pt

# Table Column Boundaries (X coordinates)
COL_BOUNDS = [28.35, 109.16, 308.44, 469.99, 566.92]
COL_WIDTHS = [
    COL_BOUNDS[1] - COL_BOUNDS[0],  # 80.81 pt: Data procesarii / Referinta bancii
    COL_BOUNDS[2] - COL_BOUNDS[1],  # 199.28 pt: Beneficiar / Ordonator
    COL_BOUNDS[3] - COL_BOUNDS[2],  # 161.55 pt: Tip tranzactie / Detalii
    COL_BOUNDS[4] - COL_BOUNDS[3],  # 96.93 pt: Suma
]

# Column text origin X coordinates
COL1_TEXT_X = 34.01   # Left margin + 5.66 pt
COL2_TEXT_X = 114.83  # Col 2 border + 5.67 pt
COL3_TEXT_X = 314.10  # Col 3 border + 5.66 pt
RIGHT_EDGE_SUMA = 564.08  # Sum column right aligned edge (Right margin - 2.84 pt)

# Colors
COLOR_TEXT_PRIMARY = (0.3451, 0.3451, 0.35686)   # #58585b - Main gray text
COLOR_TEXT_SECONDARY = (0.50588, 0.5098, 0.55294) # #81828d - Subtitle text (signatures)
COLOR_TEXT_MUTED = (0.53333, 0.53333, 0.53333)    # #888888 - "Extras de cont"
COLOR_ING_ORANGE = (1.0, 0.4, 0.0)                # #ff6600 - Orange header text & brackets
COLOR_LINE_GRAY = (0.6, 0.6, 0.6)                 # #999999 - Dividing lines (0.11 pt)
COLOR_HEADER_BG = (0.92941, 0.92941, 0.92941)    # #ededed - Table header gray background bar

# Typography
FONT_INGME = "/F1"
FONT_HELVETICA_BOLD = "/F2"
FONT_HELVETICA = "/F3"

# Vertical Row Layout
LINE_STEP = 12.00  # Vertical distance between text lines in any block/table
LINE_THICKNESS = 0.11

# Transaction Row Heights and Offsets
# In standard transaction row:
# y_baseline_line_0 = line_top + 14.59 pt (Helvetica) / + 14.70 pt (Helvetica-Bold)
# y_baseline_line_k = y_baseline_line_0 + k * 12.00 pt
# line_bottom = line_top + 23.44 + (N - 1) * 12.00 pt
PADDING_TOP_FIRST_LINE = 14.59
PADDING_BOTTOM_LINE = 8.85
ROW_HEIGHT_BASE = 23.44  # For 1-line row

# Page 1 Limits
P1_TRANSACTIONS_TOP = 345.98  # Divider line below table header
PAGE_CONTENT_BOTTOM_LIMIT = 788.50  # Beyond this, transaction moves to next page

# Continuation Pages Limits
P_CONT_TRANSACTIONS_TOP = 84.91  # Header line under bank info
P_CONT_FIRST_ROW_EXTRA_PAD = 2.84  # Extra padding on top row of continuation pages

# Last Page Signature Block
LAST_PAGE_SIGNATURE_HEIGHT = 160.0  # Space needed for end marker and signatures
