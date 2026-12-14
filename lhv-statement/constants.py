"""
constants.py - Exact geometric and typography constants for LHV Bank Statement reverse-engineering.
All coordinates in points (1 pt = 1/72 inch). A4: 595.275 x 841.875 pt.
"""

PAGE_WIDTH = 595.275
PAGE_HEIGHT = 841.875

LEFT_MARGIN = 42.525
RIGHT_MARGIN = 552.75
CONTENT_WIDTH = RIGHT_MARGIN - LEFT_MARGIN  # 510.225

PAGE_CENTER_X = 297.635

# Color definitions (RGB in 0..1 range)
COLOR_BLACK = (0.0, 0.0, 0.0)
COLOR_GRAY_LINE = (0.800000011920929, 0.800000011920929, 0.800000011920929)
COLOR_LOGO = (0.12600000202655792, 0.12600000202655792, 0.12600000202655792)

# Line thickness
LINE_THICKNESS = 0.262

# Table Columns (left, right)
COL_BOUNDS = [
    (42.525, 93.562),    # Col 0: Date
    (93.562, 236.438),   # Col 1: Sender/Receiver
    (236.438, 420.150),  # Col 2: Description/Reference no
    (420.150, 481.350),  # Col 3: Bank reference no
    (481.350, 552.750),  # Col 4: Amount
]

# Right-alignment edges
AMOUNT_RIGHT_EDGE = 548.5678
TURNOVER_RIGHT_EDGE = 550.8704
BANK_REF_RIGHT_EDGE = 478.3500

# Fonts paths
FONT_PATH_REGULAR = "fonts/NotoSans-Regular.ttf"
FONT_PATH_BOLD = "fonts/NotoSans-Bold.ttf"
FONT_PATH_SEMIBOLD = "fonts/NotoSans-SemiBold.ttf"

# LHV Logo Polygon vertices (24 points forming L, H, V connected shape)
LOGO_POLYGON = [
    (74.848, 42.525),
    (73.547, 50.957),
    (66.453, 50.957),
    (67.752, 42.529),
    (58.652, 42.529),
    (58.652, 60.445),
    (49.102, 60.445),
    (51.808, 42.529),
    (42.525, 42.528),
    (42.525, 63.525),
    (64.571, 63.525),
    (65.987, 54.012),
    (73.101, 54.012),
    (71.667, 63.525),
    (79.131, 63.525),
    (82.157, 45.617),
    (88.811, 63.525),
    (95.399, 63.525),
    (104.972, 42.528),
    (99.831, 42.527),
    (95.047, 53.562),
    (94.504, 54.903),
    (93.980, 53.558),
    (89.808, 42.529),
]

# Baseline offsets and row heights
ROW_BASE_FIRST_LINE_OFFSET = 11.40
ROW_LINE_STEP = 9.71
ROW_HEIGHT_1_LINE = 17.51
ROW_HEIGHT_2_LINES = 27.30
ROW_HEIGHT_3_LINES = 37.01
ROW_HEIGHT_TURNOVER = 17.51

# Header geometry
HEADER_TITLE_Y = 56.40
HEADER_TITLE_SIZE = 13.988
HEADER_PERIOD_Y = 71.845
HEADER_PERIOD_SIZE = 9.00

# Company details geometry
COMPANY_NAME_Y = 101.545
COMPANY_NAME_SIZE = 12.0
ADDRESS_START_Y = 122.887
ADDRESS_STEP_Y = 13.34
ADDRESS_SIZE = 8.50

# Account metadata geometry
METADATA_X = 297.635
METADATA_ACCOUNT_Y = 123.106
METADATA_SWIFT_Y = 136.532
METADATA_REGISTRY_Y = 149.955
METADATA_SIZE = 8.512

# Table header geometry
TABLE_TITLE_Y = 219.90
TABLE_TITLE_SIZE = 10.988
TABLE_HEADER_TOP_Y = 229.20
TABLE_HEADER_BOTTOM_Y = 257.9634
TABLE_HEADER_HEIGHT = TABLE_HEADER_BOTTOM_Y - TABLE_HEADER_TOP_Y  # 28.76 pt

# Footer geometry
FOOTER_GUARANTEE_Y = 798.45
FOOTER_PAGE_NUM_Y = 798.45
FOOTER_BOTTOM_Y = 808.9875
FOOTER_UNDERLINE_Y = 811.388
FOOTER_SIZE = 7.50
