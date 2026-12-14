"""
Constants and geometry definitions for Lloyds Bank statement generator.
All coordinates are in points (1 pt = 1/72 inch, A4 = 595.0 x 842.0 pt).
"""

import os
import pymupdf

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")

# Page Dimensions
PAGE_WIDTH = 595.0
PAGE_HEIGHT = 842.0
LEFT_MARGIN = 57.00
RIGHT_MARGIN = 538.00
CONTENT_WIDTH = RIGHT_MARGIN - LEFT_MARGIN  # 481.00 pt

# Colors
COLOR_BLACK = (0.0, 0.0, 0.0)
COLOR_LINE = (0.6, 0.6, 0.6)  # #999999
LINE_WIDTH = 0.6

# Fonts
FONT_REGULAR = "helv"
FONT_BOLD = "hebo"

# Logo
LOGO_PATH = os.path.join(ASSETS_DIR, "lloyds_logo_2.png")
LOGO_RECT = pymupdf.Rect(57.0, 23.0, 216.5, 66.5)

# Header
HEADER_DATE_X = 305.50
HEADER_DATE_Y = 33.00
PAGE_NUM_Y = 32.00
PAGE_NUM_RIGHT_X = 538.00

# Page 1 Customer & Account
ADDR_REQUESTED_Y = 97.00
ADDR_START_Y = 108.00
ADDR_LINE_HEIGHT = 12.00
ADDR_X = 57.00

ACCOUNT_TITLE_X = 305.50
ACCOUNT_TITLE_Y = 97.00

SORT_CODE_LABEL_X = 305.50
SORT_CODE_LABEL_Y = 120.00
SORT_CODE_VAL_X = 392.50

ACC_NUM_LABEL_X = 305.50
ACC_NUM_LABEL_Y = 132.00
ACC_NUM_VAL_X = 392.50

# Page 1 Account Type & Period
ACC_TYPE_Y_P1 = 184.05
ACC_TYPE_X = 57.00
PERIOD_Y_P1 = 184.05
PERIOD_RIGHT_X = 538.00

# Page 1 Summary
SUMMARY_TOP_LINE_Y = 199.25
SUMMARY_ROW1_Y = 224.25
SUMMARY_ROW2_Y = 241.27
SUMMARY_LEFT_COL_LABEL_X = 57.00
SUMMARY_LEFT_COL_VAL_RIGHT_X = 297.50
SUMMARY_RIGHT_COL_LABEL_X = 304.00
SUMMARY_RIGHT_COL_VAL_RIGHT_X = 538.00

# Pages 2+ Account Block
ACC_TYPE_Y_PN = 97.50
SORT_CODE_LABEL_Y_PN = 97.50
ACC_NUM_LABEL_Y_PN = 109.50

# Transactions Section
TXN_TITLE_X = 57.00
TXN_TITLE_Y_P1 = 279.25
TXN_TITLE_Y_PN = 133.00

TABLE_HEADER_TOP_Y_P1 = 294.75
TABLE_HEADER_BOTTOM_Y_P1 = 319.75
TABLE_HEADER_TOP_Y_PN = 148.50
TABLE_HEADER_BOTTOM_Y_PN = 173.50

ROW_HEIGHT = 25.00
TXN_BASELINE_OFFSET = 17.02  # from row y_top

# Column Dividers
COL_DIVIDERS = [115.66, 264.26, 303.37, 381.58, 459.79]

# Column Header Positions
COL_HEADER_DATE_X = 57.00
COL_HEADER_DESC_X = 122.16
COL_HEADER_TYPE_X = 270.76
COL_HEADER_MONEY_IN_X = 322.56
COL_HEADER_MONEY_OUT_X = 393.27
COL_HEADER_BALANCE_X = 489.97

# Transaction Column Value Positions
COL_DATE_X = 57.00
COL_DESC_X = 122.16
COL_TYPE_X = 270.76
COL_MONEY_IN_RIGHT_X = 375.07
COL_MONEY_OUT_RIGHT_X = 453.28
COL_BALANCE_RIGHT_X = 538.00

# Continued on next page
CONTINUED_X = 57.00
CONTINUED_Y_P1 = 731.75
CONTINUED_Y_PN = 735.50

# Capacities
PAGE1_TXN_CAPACITY = 16
PAGEN_TXN_CAPACITY = 22
LAST_PAGE_LEGEND_MAX_TXN = 18

# Transaction Types Legend
LEGEND_TITLE_X = 57.00
LEGEND_TITLE_Y = 645.53
LEGEND_LINE_Y = 656.00
LEGEND_ROW_START_Y = 673.55
LEGEND_ROW_STEP = 16.00

LEGEND_COL1_CODE_X = 59.00
LEGEND_COL1_TEXT_X = 85.43
LEGEND_COL2_CODE_X = 180.57
LEGEND_COL2_TEXT_X = 207.00
LEGEND_COL3_CODE_X = 302.14
LEGEND_COL3_TEXT_X = 328.57
LEGEND_COL4_CODE_X = 423.71
LEGEND_COL4_TEXT_X = 450.14

LEGEND_ROWS_DATA = [
    [("BGC", "Bank Giro Credit"), ("BP", "Bill Payments"), ("CHG", "Charge"), ("CHQ", "Cheque")],
    [("COR", "Correction"), ("CPT", "Cashpoint"), ("DD", "Direct Debit"), ("DEB", "Debit Card")],
    [("DEP", "Deposit"), ("FEE", "Fixed Service"), ("FPI", "Faster Payment In"), ("FPO", "Faster Payment Out")],
    [("MPI", "Mobile Payment In"), ("MPO", "Mobile Payment Out"), ("PAY", "Payment"), ("SO", "Standing Order")],
    [("TFR", "Transfer"), ("", ""), ("", ""), ("", "")]
]

# Footer
FOOTER_LINE1_Y = 769.00
FOOTER_PHONE_X = 209.30
FOOTER_LEGAL1_Y = 781.40
FOOTER_LEGAL2_Y = 788.80
FOOTER_LEGAL3_Y = 796.20

FOOTER_HELP_TEXT = "If you think something is incorrect, please contact us on"
FOOTER_PHONE_TEXT = " 0345 300 0000"
FOOTER_LEGAL1_TEXT = "Lloyds Bank plc. Registered Office: 25 Gresham Street, London EC2V 7HN. Registered in England and Wales no. 2065 Lloyds Bank plc"
FOOTER_LEGAL2_TEXT = "is authorised by the Prudential Regulation Authority and regulated by the Financial Conduct Authority and the Prudential Regulation"
FOOTER_LEGAL3_TEXT = "Authority under registration number 119278."
