"""Constants for Starling Bank Statement Generation (Pixel-Perfect)"""

# Page geometry (A4 in points)
PAGE_WIDTH = 595.2756
PAGE_HEIGHT = 841.8898

# Margins
LEFT_MARGIN = 30.0
RIGHT_MARGIN = 565.28
CONTENT_WIDTH = RIGHT_MARGIN - LEFT_MARGIN

# Colors (RGB normalized 0..1)
COLOR_WHITE = (1.0, 1.0, 1.0)
COLOR_BLACK = (0.0, 0.0, 0.0)
COLOR_STARLING_PURPLE = (0.196063, 0.117632, 0.215671)  # #321E37
COLOR_BOX_BG = (0.94118, 0.94118, 0.94118)             # #F0F0F0
COLOR_DIVIDER_LINE = (0.8902, 0.8902, 0.8902)          # #E3E3E3

# Fonts
FONT_REGULAR_PATH = "assets/fonts/NotoSans-Regular.ttf"
FONT_MEDIUM_PATH = "assets/fonts/NotoSans-Medium.ttf"
FONT_BOLD_PATH = "assets/fonts/NotoSans-Bold.ttf"

# Right-alignment X anchor positions
RIGHT_EDGE_HEADER = 555.64
RIGHT_EDGE_ACCOUNT_DETAILS = 284.26
RIGHT_EDGE_SUMMARY = 556.89

# Table column X positions
COL_DATE_X = 30.0
COL_TYPE_X = 93.0
COL_TRANSACTION_X = 191.0
COL_IN_RIGHT_EDGE = 444.60
COL_OUT_RIGHT_EDGE = 500.55
COL_BALANCE_RIGHT_EDGE = 564.59

# Table geometry
TABLE_HEADER_UNDERLINE_Y = 330.0
PAGE1_FIRST_ROW_Y = 342.0  # Opening balance row
PAGE1_TRANSACTION_START_Y = 354.0
PAGE1_MAX_ROW_Y = 750.0

CONT_PAGE_FIRST_ROW_Y = 102.0
CONT_PAGE_MAX_ROW_Y = 750.0
ROW_HEIGHT_STEP = 12.0

# Interest section spacing
INTEREST_MIN_SPACE = 90.0
INTEREST_TEXT_LEFT_X = 30.0
INTEREST_TABLE_LEFT_X = 230.0

# Legal Footer
FOOTER_START_Y = 769.76
FOOTER_LINE_STEP = 8.0
FOOTER_FONT_SIZE = 6.37
FOOTER_PAGE_NUM_X = 555.42
FOOTER_PAGE_NUM_Y = 829.89

FOOTER_PARAGRAPH_1 = [
    "Starling Bank is registered in England and Wales as Starling Bank Limited (No. 09092149), 5th Floor, London Fruit and Wool Exchange, 1 Duval Square, London,",
    "E1 6PW. We are authorised by the Prudential Regulation Authority and regulated by the Financial Conduct Authority and the Prudential Regulation Authority under ",
    "registration number 730166."
]

FOOTER_PARAGRAPH_2 = [
    "Our terms and conditions can be accessed via the Starling app or by our website www.starlingbank.com/legal",
    "Starling Bank Limited is a member of the Financial Services Compensation Scheme and the Financial Ombudsman Service. For further information about the ",
    "compensation provided by the FSCS, refer to the FSCS website at www.fscs.org.uk. Further details can also be found on the FSCS Information Sheet and Exclusions ",
    "List which are available in the app and on our website."
]
