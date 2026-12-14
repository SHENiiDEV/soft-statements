"""
Constants and layout specifications for Citadele Bank statements (Pixel-Perfect reverse-engineered).
"""

# Page Geometry (A4 in Landscape)
PAGE_WIDTH = 841.8889770507812
PAGE_HEIGHT = 595.2750244140625

# Table Column Boundaries (X coordinates)
# Columns:
# 0: Data
# 1: Tipas
# 2: Gavėjas / mokėtojas
# 3: Paskirtis
# 4: Mokėjimo nr.
# 5: Banko nuor.
# 6: Deb. suma
# 7: Kred. suma
COL_X = [56.69, 107.71, 218.27, 405.35, 530.08, 615.12, 700.16, 756.85, 813.54]

# Cell padding
CELL_PADDING_LEFT = 2.50
CELL_PADDING_RIGHT = 2.50

# Amount Right Edges
DEB_SUMA_RIGHT_EDGE = 754.35
KRED_SUMA_RIGHT_EDGE = 811.04

# Summary block alignment anchors
TOTALS_LABEL_RIGHT_EDGE = 726.50
TOTALS_VALUE_RIGHT_EDGE = 813.54
TOTALS_WIDE_VALUE_RIGHT_EDGE = 818.00

# Footer left margin
FOOTER_LEFT_MARGIN = 53.05
OPENING_BALANCE_LABEL_X = 648.16
OPENING_BALANCE_VAL_RIGHT = 813.54

# Typography
FONT_SIZE_BODY = 8.0
FONT_SIZE_SMALL = 6.0
LINE_PITCH = 9.60
ROW_BASE_HEIGHT = 14.60  # Height for a 1-line row

# Colors
COLOR_CITADELE_RED = (0.8510000109672546, 0.027499983087182045, 0.18820010125637054)  # #D90730
COLOR_BORDER = (0.5019454956054688, 0.502021849155426, 0.5019302368164062)            # #808080
COLOR_BLACK = (0.0, 0.0, 0.0)
COLOR_BLUE = (0.0, 0.0, 1.0)
BORDER_LINE_WIDTH = 1.0

# Vertical positioning anchors
PAGE1_HEADER_TOP = 188.76
PAGE1_HEADER_BOTTOM = 203.36
PAGE1_FIRST_ROW_Y = 203.36
CONTINUATION_FIRST_ROW_Y = 28.35
PAGE_BOTTOM_LIMIT = 558.00

# Fonts paths
FONT_REGULAR_PATH = "assets/fonts/arial.ttf"
FONT_BOLD_PATH = "assets/fonts/arialbd.ttf"
