"""
HSBC UK Bank Statement Constants (Pixel-Perfect Metrics)
Derived from vector & stream reverse-engineering of genuine HSBC UK statements.
"""

# Page Dimensions (Points, 1 pt = 1/72 inch)
PAGE_WIDTH = 595.44
PAGE_HEIGHT = 841.68

# Fonts
FONT_REGULAR = "times-roman"
FONT_BOLD = "times-bold"
FONT_BOLD_ITALIC = "times-bolditalic"

# Colors (RGB normalized 0.0 - 1.0)
COLOR_BLACK = (0.0, 0.0, 0.0)
COLOR_WHITE = (1.0, 1.0, 1.0)
COLOR_RED = (1.0, 0.0, 0.0)      # Used for "Your Statement" header

# Standard text sizes
SIZE_TITLE = 16.0
SIZE_HEADER_LARGE = 12.0
SIZE_HEADER_MEDIUM = 10.0
SIZE_BODY = 9.0
SIZE_TABLE = 8.0

# ----------------- PAGE 1 METRICS -----------------
# Header Brand & Contact
P1_LOGO_BBOX = (44.0, 37.20, 242.40, 62.15)  # (x0, y0, x1, y1)

# Contact info (top right)
P1_CONTACT_TEL_ORIGIN = (439.10, 78.08)       # Times-Roman 10pt
P1_CALL_TIMES_ORIGIN = (461.90, 88.28)        # Times-Roman 8pt
P1_TEXT_PHONE_ORIGIN = (437.90, 99.68)        # Times-Roman 10pt
P1_DEAF_IMPAIRED_ORIGIN = (394.10, 109.88)    # Times-Roman 8pt
P1_WEBSITE_ORIGIN = (479.90, 121.28)          # Times-Roman 10pt
P1_YOUR_STATEMENT_ORIGIN = (437.60, 148.88)   # Times-Roman 16pt, Red

# Recipient Address (left)
P1_ADDRESS_X = 60.80
P1_ADDRESS_START_Y = 162.38
P1_ADDRESS_LINE_HEIGHT = 10.80                # Times-Roman 9pt

# Barcode
P1_BARCODE_BBOX = (60.96, 234.24, 176.88, 248.88)

# Account Summary Table (Halftone box & rows)
P1_SUMMARY_BOX_BBOX = (355.70, 191.70, 559.70, 282.90)
P1_SUMMARY_TITLE_ORIGIN = (360.20, 206.78)    # Times-Bold 10pt
P1_SUMMARY_LABEL_X = 360.20
P1_SUMMARY_VALUE_RIGHT_X = 547.00             # Value right-aligned
P1_SUMMARY_ROWS_Y = {
    "opening_balance": 222.68,
    "payments_in": 236.78,
    "payments_out": 251.48,
    "closing_balance": 265.58,
    "overdraft_limit": 279.38,
}

# Middle Metadata block
P1_PERIOD_ORIGIN = (52.40, 350.18)            # Times-Bold 12pt
P1_IBAN_LABEL_ORIGIN = (355.70, 321.98)       # Times-Bold 9pt
P1_IBAN_VALUE_ORIGIN = (355.70, 332.78)       # Times-Roman 9pt
P1_BIC_LABEL_ORIGIN = (355.70, 347.78)        # Times-Bold 9pt
P1_BIC_VALUE_ORIGIN = (355.70, 358.58)        # Times-Roman 9pt

# Account Details Header & Values (Page 1)
P1_ACC_LABELS_Y = 386.78                      # Times-Bold 9pt
P1_ACC_VALUES_Y = 398.78                      # Times-Roman 9pt
P1_ACC_NAME_X = 52.40
P1_ACC_NAME_WORD2_X = 90.80                   # "Name"
P1_SORTCODE_X = 355.70
P1_ACC_NUMBER_X = 414.80
P1_ACC_NUMBER_WORD2_X = 453.20               # "Number"
P1_SHEET_LABEL_X = 493.10                     # "Sheet"
P1_SHEET_NUMBER_WORD2_X = 521.00              # "Number"
P1_SHEET_NUMBER_X = 493.10                    # Sheet value position

# Table Header Banner (Page 1)
P1_TABLE_BANNER_BBOX = (49.70, 422.70, 563.30, 453.90)
P1_TABLE_TITLE_ORIGIN = (53.30, 435.98)       # Times-Bold 12pt
P1_COL_HEADERS_Y = 447.98                     # Times-BoldItalic 8pt
P1_COL_DATE_X = 53.30
P1_COL_TYPE_DETAILS_X = 116.60
P1_COL_PAID_OUT_X = 349.70
P1_COL_PAID_IN_X = 437.90
P1_COL_BALANCE_X = 513.20

# Table Transactions (Page 1)
P1_BROUGHT_FORWARD_Y = 475.28                 # Times-Bold 8pt
P1_TX_START_Y = 486.08
P1_TX_LINE_STEP = 11.40
P1_TX_MAX_LINES = 27                          # When carried forward is at bottom
P1_CARRIED_FORWARD_BOTTOM_Y = 795.38          # Times-Bold 8pt

# Bottom Branch Address (Page 1 & 2+)
BRANCH_ADDRESS_ORIGIN = (52.40, 815.78)       # Times-Roman 9pt


# ----------------- CONTINUATION PAGES (PAGE 2+) -----------------
P2_LOGO_BBOX = (44.0, 37.20, 242.40, 62.15)
P2_PERIOD_ORIGIN = (52.40, 133.88)            # Times-Bold 12pt

# Account Details Header & Values (Page 2+)
P2_ACC_LABELS_Y = 162.38                      # Times-Bold 9pt
P2_ACC_VALUES_Y = 174.38                      # Times-Roman 9pt
P2_ACC_NAME_X = 52.40
P2_ACC_NAME_WORD2_X = 90.80                   # "Name"
P2_SORTCODE_X = 368.30
P2_ACC_NUMBER_X = 414.80
P2_ACC_NUMBER_WORD2_X = 453.20               # "Number"
P2_SHEET_LABEL_X = 495.50                     # "Sheet"
P2_SHEET_NUMBER_WORD2_X = 523.40              # "Number"
P2_SHEET_NUMBER_X = 496.10                    # Sheet value position

# Table Header Banner (Page 2+)
P2_TABLE_BANNER_BBOX = (48.80, 201.30, 562.40, 232.50)
P2_TABLE_TITLE_ORIGIN = (52.40, 214.58)       # Times-Bold 12pt
P2_COL_HEADERS_Y = 226.58                     # Times-BoldItalic 8pt
P2_COL_DATE_X = 52.40
P2_COL_TYPE_DETAILS_X = 115.70
P2_COL_PAID_OUT_X = 348.80
P2_COL_PAID_IN_X = 437.00
P2_COL_BALANCE_X = 512.30

# Table Transactions (Page 2+)
P2_BROUGHT_FORWARD_Y = 246.68                 # Times-Bold 8pt
P2_TX_START_Y = 254.78
P2_TX_LINE_STEP = 11.40
P2_TX_MAX_LINES = 44                          # When carried forward is at bottom
P2_CARRIED_FORWARD_BOTTOM_Y = 757.88          # Times-Bold 8pt


# ----------------- COLUMN DATA ALIGNMENT -----------------
# Page 1 Columns
P1_DATA_DATE_X = 53.30
P1_DATA_TYPE_X = 113.00
P1_DATA_DESC_X = 140.30
P1_DATA_PAID_OUT_1DIGIT_X = 376.10            # 4.50 pt shift per extra integer digit
P1_DATA_PAID_IN_2DIGIT_X = 454.40
P1_DATA_PAID_IN_3DIGIT_X = 449.90
P1_DATA_BALANCE_RIGHT_EDGE = 550.50
P1_DATA_OD_FLAG_X = 555.50

# Page 2+ Columns (Shifted by -0.90 pt)
P2_DATA_DATE_X = 52.40
P2_DATA_TYPE_X = 112.10
P2_DATA_DESC_X = 139.40
P2_DATA_PAID_OUT_1DIGIT_X = 375.20
P2_DATA_PAID_IN_2DIGIT_X = 453.50
P2_DATA_PAID_IN_3DIGIT_X = 449.00
P2_DATA_BALANCE_RIGHT_EDGE = 549.60
P2_DATA_OD_FLAG_X = 555.50


# ----------------- FSCS BLOCK METRICS -----------------
FSCS_SPACING_AFTER_BALANCE = 10.12            # Distance from CARRIED FORWARD baseline to banner top
FSCS_BANNER_HEIGHT = 31.20
FSCS_BANNER_WIDTH = 513.60
FSCS_BLOCK_TOTAL_HEIGHT = 145.0               # Minimum clearance required on page
