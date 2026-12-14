"""
Transaction Synthesizer and Mandatory Transaction Engine for Chase Bank Statements.
Enables generating complete statements with user-specified mandatory transactions and realistic merchant spending.
"""

import random
import datetime
from decimal import Decimal
from typing import List, Dict, Any, Optional
from chase.models import Transaction, StatementData, CustomerAddress, AccountDetails


# Authentic Chase merchant catalog
MERCHANTS_BY_CATEGORY = {
    "GBP": {
        "groceries": [
            ("Tesco", "Purchase", (-35.0, -2.10)),
            ("Asda", "Purchase", (-45.0, -1.20)),
            ("Home Bargains", "Purchase", (-25.0, -0.89)),
            ("Heron Foods", "Purchase", (-19.63, -0.89)),
            ("One Stop", "Purchase", (-12.0, -1.45)),
            ("Select & Save", "Purchase", (-8.0, -0.79)),
            ("ALDI", "Purchase", (-65.0, -4.50)),
            ("Lidl", "Purchase", (-55.0, -3.20))
        ],
        "food_dining": [
            ("Greggs", "Purchase", (-6.50, -1.35)),
            ("McDonald's", "Purchase", (-22.50, -4.50)),
            ("Uber Eats", "Purchase", (-32.0, -6.50)),
            ("Nando's", "Purchase", (-42.0, -8.50)),
            ("Domino's Pizza", "Purchase", (-32.0, -14.50)),
            ("Tony S Burger Bar", "Purchase", (-15.0, -5.00)),
            ("Turtle Bay Coventry", "Purchase", (-35.0, -9.00))
        ],
        "transport": [
            ("NX Bus", "Purchase", (-5.50, -1.40)),
            ("Uber", "Purchase", (-38.0, -3.50)),
            ("Bolt", "Purchase", (-18.0, -4.50))
        ],
        "shopping_health": [
            ("Boots", "Purchase", (-25.0, -3.65)),
            ("H&M", "Purchase", (-65.0, -8.50)),
            ("PureGym", "Purchase", (-39.99, -8.99)),
            ("Spotify", "Purchase", (-12.99, -12.99)),
            ("Playstation", "Purchase", (-59.99, -7.99))
        ],
        "transfers": [
            ("From Chase Saver", "Transfer", (10.0, 150.0)),
            ("From Rewards", "Transfer", (0.25, 1.25)),
            ("To Mum Savings - Chase", "Payment", (-350.0, -20.0)),
            ("Cash withdrawal, Royal Bank of Scotland, COVENTRY, CV6 3EX", "Cash withdrawal", (-80.0, -40.0))
        ]
    },
    "EUR": {
        "groceries": [
            ("Mercadona", "Purchase", (-45.0, -2.50)),
            ("Carrefour", "Purchase", (-65.0, -3.50)),
            ("Lidl", "Purchase", (-35.0, -1.80)),
            ("Aldi", "Purchase", (-40.0, -2.20)),
            ("Dia", "Purchase", (-18.0, -1.50))
        ],
        "food_dining": [
            ("Deliveroo", "Purchase", (-28.0, -8.50)),
            ("Uber Eats", "Purchase", (-32.0, -9.50)),
            ("Café de Paris", "Purchase", (-18.0, -3.20)),
            ("McDonald's", "Purchase", (-22.0, -5.50)),
            ("Burger King", "Purchase", (-16.0, -4.80))
        ],
        "transport": [
            ("Bolt", "Purchase", (-22.0, -4.50)),
            ("Uber", "Purchase", (-35.0, -5.20)),
            ("Metro Ticket", "Purchase", (-4.20, -1.80))
        ],
        "shopping_health": [
            ("Zara", "Purchase", (-85.0, -14.99)),
            ("H&M", "Purchase", (-55.0, -9.99)),
            ("Pharmacie Centrale", "Purchase", (-24.0, -4.50)),
            ("Spotify", "Purchase", (-12.99, -12.99))
        ],
        "transfers": [
            ("From Chase Saver", "Transfer", (20.0, 200.0)),
            ("From Rewards", "Transfer", (0.50, 2.50)),
            ("To Savings Account", "Payment", (-300.0, -50.0))
        ]
    },
    "USD": {
        "groceries": [
            ("Trader Joe's", "Purchase", (-55.0, -4.50)),
            ("Whole Foods", "Purchase", (-75.0, -8.50)),
            ("Target", "Purchase", (-45.0, -3.20)),
            ("Walmart", "Purchase", (-60.0, -5.00))
        ],
        "food_dining": [
            ("Starbucks", "Purchase", (-8.50, -3.45)),
            ("Chipotle", "Purchase", (-22.0, -10.50)),
            ("DoorDash", "Purchase", (-38.0, -12.00)),
            ("Sweetgreen", "Purchase", (-19.50, -12.50))
        ],
        "transport": [
            ("Uber", "Purchase", (-45.0, -6.50)),
            ("Lyft", "Purchase", (-32.0, -7.50)),
            ("MTA Subway", "Purchase", (-2.90, -2.90))
        ],
        "shopping_health": [
            ("CVS Pharmacy", "Purchase", (-28.0, -4.50)),
            ("Walgreens", "Purchase", (-32.0, -5.00)),
            ("Amazon", "Purchase", (-85.0, -12.00)),
            ("Apple.com/bill", "Purchase", (-14.99, -2.99))
        ],
        "transfers": [
            ("From Chase Saver", "Transfer", (50.0, 300.0)),
            ("From Chase Rewards", "Transfer", (1.00, 5.00)),
            ("Zelle Transfer to Family", "Payment", (-250.0, -50.0))
        ]
    }
}


def generate_synthesized_statement(
    account_holder: str,
    recipient_name: str,
    address_lines: List[str],
    account_number: str,
    sort_code: str,
    start_date: datetime.date,
    end_date: datetime.date,
    opening_balance: Decimal,
    target_closing_balance: Optional[Decimal] = None,
    mandatory_transactions: Optional[List[Dict[str, Any]]] = None,
    currency_code: str = "GBP"
) -> StatementData:
    """
    Synthesize a full bank statement containing mandatory transactions and realistic daily spending.
    Ensures mathematical accuracy and exact financial totals.
    """
    currency_code = currency_code.upper()
    sym = "£" if currency_code == "GBP" else ("€" if currency_code == "EUR" else "$")

    catalog = MERCHANTS_BY_CATEGORY.get(currency_code, MERCHANTS_BY_CATEGORY["GBP"])

    # Collect mandatory transactions
    mand_txs = []
    if mandatory_transactions:
        for t in mandatory_transactions:
            dt = t["date"]
            if isinstance(dt, str):
                # accept "YYYY-MM-DD" or "DD Mon YYYY"
                try:
                    dt_parsed = datetime.datetime.strptime(dt, "%Y-%m-%d").date()
                except ValueError:
                    dt_parsed = datetime.datetime.strptime(dt, "%d %b %Y").date()
            else:
                dt_parsed = dt

            mand_txs.append({
                "date_obj": dt_parsed,
                "date_str": dt_parsed.strftime("%d %b %Y"),
                "description": t["description"],
                "type": t.get("type", "Payment" if Decimal(str(t["amount"])) > 0 else "Purchase"),
                "amount": Decimal(str(t["amount"])),
                "is_mandatory": True
            })

    # Generate daily filler transactions across period
    total_days = (end_date - start_date).days + 1
    all_generated = list(mand_txs)

    # Categories to pick from
    categories = ["groceries", "food_dining", "transport", "shopping_health"]

    random.seed(42)  # reproducible

    for d in range(total_days):
        day_date = start_date + datetime.timedelta(days=d)
        date_str = day_date.strftime("%d %b %Y")

        # Decide how many small transactions on this day (0 to 4)
        num_day_txs = random.choices([0, 1, 2, 3, 4], weights=[0.1, 0.35, 0.35, 0.15, 0.05])[0]
        
        for _ in range(num_day_txs):
            cat = random.choice(categories)
            item = random.choice(catalog[cat])
            merchant, tx_type, (max_val, min_val) = item
            amt_flt = round(random.uniform(min_val, max_val), 2)
            amt = Decimal(str(amt_flt))

            all_generated.append({
                "date_obj": day_date,
                "date_str": date_str,
                "description": merchant,
                "type": tx_type,
                "amount": amt,
                "is_mandatory": False
            })

    # Sort chronologically
    all_generated.sort(key=lambda x: x["date_obj"])

    # If target_closing_balance is provided, adjust filler transactions to hit target exactly
    if target_closing_balance is not None:
        target_cb = Decimal(str(target_closing_balance))
        current_sum = opening_balance + sum(t["amount"] for t in all_generated)
        diff = target_cb - current_sum

        if diff != 0:
            # Add an adjustment transaction or transfer on the penultimate day
            adj_date = end_date - datetime.timedelta(days=1)
            if diff > 0:
                all_generated.append({
                    "date_obj": adj_date,
                    "date_str": adj_date.strftime("%d %b %Y"),
                    "description": "From Chase Saver",
                    "type": "Transfer",
                    "amount": diff,
                    "is_mandatory": False
                })
            else:
                all_generated.append({
                    "date_obj": adj_date,
                    "date_str": adj_date.strftime("%d %b %Y"),
                    "description": "To Chase Saver",
                    "type": "Transfer",
                    "amount": diff,
                    "is_mandatory": False
                })
            all_generated.sort(key=lambda x: x["date_obj"])

    # Build Transaction objects
    tx_objs = [
        Transaction(
            date=t["date_str"],
            description=t["description"],
            type=t["type"],
            amount=t["amount"],
            is_mandatory=t["is_mandatory"]
        )
        for t in all_generated
    ]

    period_str = f"{start_date.strftime('%d %B %Y')} - {end_date.strftime('%d %B %Y')}"

    return StatementData(
        account_holder=account_holder,
        recipient_name=recipient_name,
        customer_address=CustomerAddress(
            recipient_name=recipient_name,
            lines=address_lines
        ),
        account_details=AccountDetails(
            account_name=f"{account_holder}'s Account",
            account_number=account_number,
            sort_code=sort_code
        ),
        period=period_str,
        currency_symbol=sym,
        currency_code=currency_code,
        interest_rate_aer="0%",
        opening_balance=opening_balance,
        transactions=tx_objs
    )
