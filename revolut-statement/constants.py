"""
constants.py - Exact geometric coordinates, typography, and layout constants
for Revolut Bank Statements (Pixel-Perfect Reverse-Engineered).
"""

from decimal import Decimal

# Page Dimensions (A4 Points: 1 pt = 1/72 inch)
PAGE_WIDTH = 595.28
PAGE_HEIGHT = 841.88

# Margins & Primary X Bounds
LEFT_MARGIN = 39.67
RIGHT_MARGIN = 555.59
CONTENT_WIDTH = RIGHT_MARGIN - LEFT_MARGIN  # 515.92 pt

# Primary Colors (RGB normalized 0.0 - 1.0)
COLOR_TEXT = (25 / 255.0, 28 / 255.0, 31 / 255.0)       # #191c1f
COLOR_TEXT_HEX = 0x191c1f
COLOR_BLACK = (0.0, 0.0, 0.0)                            # #000000
COLOR_LINE = (0.0, 0.0, 0.0)

# Typography (Font Sizes)
FONT_SIZE_TITLE = 20.63
FONT_SIZE_SECTION_HEADER = 12.38
FONT_SIZE_CUSTOMER_NAME = 12.38
FONT_SIZE_BODY = 8.25
FONT_SIZE_PHONE_QR = 7.43
FONT_SIZE_LEGAL_FOOTER = 6.19
FONT_SIZE_SUBLINE = 4.50

# Font Family Paths
FONT_REGULAR_PATH = "assets/fonts/Roboto-Regular.ttf"
FONT_MEDIUM_PATH = "assets/fonts/Roboto-Medium.ttf"
FONT_BOLD_PATH = "assets/fonts/Roboto-Bold.ttf"
LOGO_PATH = "assets/revolut_logo.png"
QR_CODE_PATH = "assets/qr_code.png"

# Header Geometry
LOGO_BBOX = (39.67, 73.42, 125.17, 92.25)
LOGO_WIDTH = 85.50
LOGO_HEIGHT = 18.83

HEADER_TITLE_Y = 85.05
HEADER_GEN_DATE_Y = 98.18
HEADER_ENTITY_Y = 110.55

# Customer Details Geometry (Page 1)
CUSTOMER_NAME_Y = 153.30
CUSTOMER_ADDR_START_Y = 176.22
CUSTOMER_ADDR_LINE_STEP = 12.37

# Account Metadata Table (Page 1 Top Right)
METADATA_LABEL_X = 352.99
METADATA_VALUE_X = 419.48
METADATA_IBAN_Y = 176.97
METADATA_BIC_Y = 189.34
METADATA_SORT_CODE_Y = 211.47
METADATA_ACCOUNT_NO_Y = 223.84

# Balance Summary Table (Page 1)
SUMMARY_TITLE_Y = 274.05
SUMMARY_HEADER_TOP_LINE_Y = 290.72
SUMMARY_HEADER_BOT_LINE_Y = 318.31
SUMMARY_HEADER_TEXT_Y = 306.16
SUMMARY_CLOSING_L1_Y = 299.97
SUMMARY_CLOSING_L2_Y = 312.34

SUMMARY_COL_PRODUCT_X = 42.67
SUMMARY_COL_OPENING_X = 252.98
SUMMARY_COL_MONEY_OUT_X = 335.06
SUMMARY_COL_MONEY_IN_X = 417.11
SUMMARY_COL_CLOSING_RIGHT_X = 555.58

SUMMARY_ROW1_TOP_Y = 318.31
SUMMARY_ROW1_MAIN_Y = 331.47
SUMMARY_ROW1_SUB_Y = 339.19
SUMMARY_ROW1_BOT_Y = 343.43

SUMMARY_ROW2_TOP_Y = 343.43
SUMMARY_ROW2_MAIN_Y = 356.22
SUMMARY_ROW2_BOT_Y = 368.0  # visual boundary
SUMMARY_NOTE_Y = 372.57

# Pending Table (Page 1)
PENDING_TITLE_Y = 420.68
PENDING_HEADER_LINE_Y = 452.56
PENDING_HEADER_TEXT_Y = 446.59
PENDING_COL_DATE_X = 42.67
PENDING_COL_DESC_X = 124.76
PENDING_COL_OUT_X = 335.06
PENDING_COL_IN_X = 417.11

# Account Transactions Table
P1_TRANSACTIONS_TITLE_Y = 535.43
P1_TRANSACTIONS_HEADER_TEXT_Y = 561.34
P1_TRANSACTIONS_HEADER_LINE_Y = 567.30
P1_TRANSACTIONS_FIRST_ROW_TOP_Y = 567.30

P2_TRANSACTIONS_HEADER_TEXT_Y = 148.47
P2_TRANSACTIONS_HEADER_LINE_Y = 154.43
P2_TRANSACTIONS_FIRST_ROW_TOP_Y = 154.62

TABLE_COL_DATE_X = 42.67
TABLE_COL_DESC_X = 124.76
TABLE_COL_OUT_X = 335.06
TABLE_COL_IN_X = 417.11
TABLE_COL_BALANCE_RIGHT_X = 555.59

TABLE_LINE_X0 = 42.67
TABLE_LINE_X1 = 555.60
LINE_WIDTH_HEADER = 0.75
LINE_WIDTH_ROW = 0.37

# Row Spacing Metrics
ROW_MAIN_TEXT_DY = 12.79       # from y_top to baseline
ROW_SUBLINE_1_DY = 20.13       # from y_top to 1st subline baseline (12.79 + 7.34)
ROW_SUBLINE_STEP_DY = 5.25     # step between subsequent sublines

ROW_HEIGHT_0_SUBLINE = 19.13   # for transactions with 0 sublines
ROW_HEIGHT_1_SUBLINE = 24.00   # 1 subline
ROW_HEIGHT_2_SUBLINES = 29.25  # 2 sublines
ROW_HEIGHT_3_SUBLINES = 34.50  # 3 sublines
ROW_HEIGHT_4_SUBLINES = 39.75  # 4 sublines

MAX_TABLE_Y_P1 = 690.00        # Max table Y on Page 1 before page break
MAX_TABLE_Y_PAGE_N = 700.00    # Max table Y on Page 2+ before page break

# Reverted Table
REVERTED_HEADER_DY = 25.92     # from section title to header text
REVERTED_LINE_DY = 31.84       # from section title to header line

# Footer Geometry (Bottom of every page)
FOOTER_QR_BBOX = (41.17, 739.77, 78.67, 777.27)
FOOTER_QR_SIZE = 37.50

FOOTER_HELP_X = 85.43
FOOTER_HELP_L1_Y = 747.42
FOOTER_HELP_L2_Y = 757.17
FOOTER_HELP_L3_Y = 768.16
FOOTER_HELP_L4_Y = 777.91

FOOTER_LEGAL_X = 188.25
FOOTER_LEGAL_START_Y = 745.54
FOOTER_LEGAL_STEP_Y = 6.19

FOOTER_COPYRIGHT_X = 39.67
FOOTER_COPYRIGHT_Y = 796.24
FOOTER_PAGE_NUM_RIGHT_X = 555.59
FOOTER_PAGE_NUM_Y = 796.24

# Supported Currencies Metadata
CURRENCIES = {
    "GBP": {
        "symbol": "£",
        "name": "GBP",
        "country_entity": "UK",
        "entity_name": "Revolut Ltd",
        "fca_disclaimer": True,
        "phone": "+44 20 3322 8352",
        "sort_code": True,
    },
    "EUR": {
        "symbol": "€",
        "name": "EUR",
        "country_entity": "EU",
        "entity_name": "Revolut Bank UAB",
        "fca_disclaimer": False,
        "phone": "+370 5 214 3608",
        "sort_code": False,
    },
    "USD": {
        "symbol": "$",
        "name": "USD",
        "country_entity": "US",
        "entity_name": "Revolut Technologies Inc.",
        "fca_disclaimer": False,
        "phone": "+1 844 744 3512",
        "sort_code": False,
    },
    "PLN": {
        "symbol": "zł",
        "name": "PLN",
        "country_entity": "EU",
        "entity_name": "Revolut Bank UAB",
        "fca_disclaimer": False,
        "phone": "+370 5 214 3608",
        "sort_code": False,
    },
    "CHF": {
        "symbol": "CHF",
        "name": "CHF",
        "country_entity": "EU",
        "entity_name": "Revolut Bank UAB",
        "fca_disclaimer": False,
        "phone": "+370 5 214 3608",
        "sort_code": False,
    },
    "CAD": {
        "symbol": "CA$",
        "name": "CAD",
        "country_entity": "CA",
        "entity_name": "Revolut Ltd",
        "fca_disclaimer": False,
        "phone": "+44 20 3322 8352",
        "sort_code": False,
    }
}
