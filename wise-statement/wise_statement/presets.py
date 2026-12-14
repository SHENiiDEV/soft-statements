"""Pre-configured currency profiles and regional regulatory defaults for Wise."""

from typing import Dict, Any, List
from .models import CompanyInfo, AccountDetails


CURRENCY_PRESETS: Dict[str, Dict[str, Any]] = {
    "GBP": {
        "currency": "GBP",
        "timezone": "GMT+01:00",
        "company": CompanyInfo(
            name="Wise Payments Ltd.",
            address_lines=[
                "1st Floor, Worship Square, 65 Clifton Street",
                "London",
                "EC2A 4JE",
                "United Kingdom"
            ],
            disclaimer_lines=[
                "Wise Payments Limited, trading as Wise, is an Authorised Electronic Money Institution under firm reference number 900507 with the UK ",
                "Financial Conduct Authority (FCA). Wise Payments Limited is registered in England and Wales with Companies House under company number ",
                "7209813. Tel: +44 (0) 203 6950 999"
            ],
            help_url="wise.com/help"
        ),
        "fields": {
            "col2_label1": "Account number",
            "col2_label2": "IBAN",
            "col3_label1": "UK sort code",
            "col3_label2": "Swift/BIC"
        }
    },
    "EUR": {
        "currency": "EUR",
        "timezone": "GMT+02:00",
        "company": CompanyInfo(
            name="Wise Payments Ltd.",
            address_lines=[
                "1st Floor, Worship Square, 65 Clifton Street",
                "London",
                "EC2A 4JE",
                "United Kingdom"
            ],
            disclaimer_lines=[
                "Wise Payments Limited, trading as Wise, is an Authorised Electronic Money Institution under firm reference number 900507 with the UK ",
                "Financial Conduct Authority (FCA). Wise Payments Limited is registered in England and Wales with Companies House under company number ",
                "7209813. Tel: +44 (0) 203 6950 999"
            ],
            help_url="wise.com/help"
        ),
        "fields": {
            "col2_label1": "IBAN",
            "col2_label2": "",
            "col3_label1": "Swift/BIC",
            "col3_label2": ""
        }
    },
    "USD": {
        "currency": "USD",
        "timezone": "EDT",
        "company": CompanyInfo(
            name="Wise US Inc.",
            address_lines=[
                "30 W. 26th Street, Sixth Floor",
                "New York",
                "NY 10010",
                "United States"
            ],
            disclaimer_lines=[
                "Wise US Inc. is registered with the Financial Crimes Enforcement Network (FinCEN) under MSB registration number 31000185959957. ",
                "Wise is licensed as a money transmitter in the states listed on our website. Consumer Advisory: Licensed by the NY Department of Financial Services. ",
                "Tel: +1 (844) 925-0158"
            ],
            help_url="wise.com/help"
        ),
        "fields": {
            "col2_label1": "Routing number (ACH)",
            "col2_label2": "Account number",
            "col3_label1": "Routing number (Wire)",
            "col3_label2": "Swift/BIC"
        }
    }
}


def get_preset_for_currency(currency: str) -> Dict[str, Any]:
    """Returns currency profile preset or generic default if currency not explicitly registered."""
    curr = currency.upper().strip()
    if curr in CURRENCY_PRESETS:
        return CURRENCY_PRESETS[curr]

    # Default fallback
    return {
        "currency": curr,
        "timezone": "UTC",
        "company": CompanyInfo(
            name="Wise Payments Ltd.",
            address_lines=[
                "1st Floor, Worship Square, 65 Clifton Street",
                "London",
                "EC2A 4JE",
                "United Kingdom"
            ],
            disclaimer_lines=[
                "Wise Payments Limited, trading as Wise, is an Authorised Electronic Money Institution under firm reference number 900507 with the UK ",
                "Financial Conduct Authority (FCA). Wise Payments Limited is registered in England and Wales with Companies House under company number ",
                "7209813. Tel: +44 (0) 203 6950 999"
            ],
            help_url="wise.com/help"
        ),
        "fields": {
            "col2_label1": "Account number",
            "col2_label2": "IBAN",
            "col3_label1": "Bank code",
            "col3_label2": "Swift/BIC"
        }
    }
