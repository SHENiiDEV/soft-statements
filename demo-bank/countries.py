"""Страны, валюты и вымышленные продавцы для fallback-генератора.

Все названия продавцов и работодателей выдуманы. Запись пула: (название, категория,
минимум, максимум) — суммы в единицах «типичной» валюты страны; generator.py
масштабирует их под выбранную валюту.
"""

CURRENCIES = {
    "RON": {"symbol": "lei", "name": "Румынский лей", "scale": 5.0},
    "EUR": {"symbol": "€", "name": "Евро", "scale": 1.0},
    "GBP": {"symbol": "£", "name": "Фунт стерлингов", "scale": 0.85},
    "USD": {"symbol": "$", "name": "Доллар США", "scale": 1.1},
    "CHF": {"symbol": "CHF", "name": "Швейцарский франк", "scale": 0.95},
    "PLN": {"symbol": "zł", "name": "Польский злотый", "scale": 4.3},
    "SEK": {"symbol": "kr", "name": "Шведская крона", "scale": 11.0},
    "DKK": {"symbol": "kr", "name": "Датская крона", "scale": 7.5},
    "NOK": {"symbol": "kr", "name": "Норвежская крона", "scale": 11.5},
    "CZK": {"symbol": "Kč", "name": "Чешская крона", "scale": 25.0},
}

# Категории, которые понимает fallback-генератор. ИИ может возвращать любые строки.
CATEGORIES = (
    "Groceries", "Cafe", "Restaurant", "Taxi", "Transport", "Shopping", "Utilities",
    "Telecom", "Health", "Entertainment", "Subscription", "Fuel", "Pharmacy", "Salary", "Transfer",
)

_GENERIC_POOL = [
    ("Moonberry Grocers", "Groceries", 6, 85), ("Copper Kettle Cafe", "Cafe", 3, 9),
    ("Paper Fox Books", "Shopping", 8, 45), ("Brightspark Energy", "Utilities", 45, 120),
    ("Cloudhop Mobile", "Telecom", 10, 35), ("Otter Street Pharmacy", "Pharmacy", 4, 30),
    ("Lantern & Thyme Bistro", "Restaurant", 18, 70), ("Swift Finch Taxi", "Taxi", 7, 28),
    ("Blinkbus City Travel", "Transport", 2, 12), ("Starlit Screen Cinema", "Entertainment", 9, 24),
    ("Streamnest Media", "Subscription", 6, 15), ("Willow Petrol Demo", "Fuel", 30, 80),
    ("Hollowbrook Clinic", "Health", 20, 90),
]

COUNTRIES = {
    "RO": {"name": "Румыния", "currency": "RON", "language": "Romanian",
           "salary_label": "Salariu", "employers": ["Exemplu Software SRL"],
           "iban_length": 24, "pool": _GENERIC_POOL},
    "GB": {
        "name": "Великобритания", "currency": "GBP", "language": "English",
        "salary_label": "Salary", "employers": ["Example Widgets Ltd", "Sample Robotics Ltd"],
        "iban_length": 22,
        "pool": _GENERIC_POOL,
    },
    "EE": {
        "name": "Эстония", "currency": "EUR", "language": "Estonian",
        "salary_label": "Töötasu", "employers": ["Näidis Tarkvara OÜ", "Proovi Puit OÜ"],
        "iban_length": 20,
        "pool": [
            ("Kuukala Toidupood", "Groceries", 5, 80), ("Kohvik Udusulg", "Cafe", 3, 8),
            ("Siniratas Transport", "Transport", 2, 15), ("Raamatukoi Näidispood", "Shopping", 8, 50),
            ("Virmaline Energia Demo", "Utilities", 35, 130), ("Pilvelind Mobiil", "Telecom", 8, 30),
            ("Apteek Kummeliõis", "Pharmacy", 4, 35), ("Restoran Hõbekuu", "Restaurant", 15, 65),
            ("Takso Kiirlind", "Taxi", 6, 25), ("Kino Tähesära", "Entertainment", 8, 20),
            ("Voognest Meedia", "Subscription", 6, 14), ("Paju Tankla Demo", "Fuel", 30, 75),
            ("Kliinik Lepaoja", "Health", 20, 80),
        ],
    },
    "LV": {
        "name": "Латвия", "currency": "EUR", "language": "Latvian",
        "salary_label": "Darba alga", "employers": ["Paraugs Programmatūra SIA", "Piemēra Koks SIA"],
        "iban_length": 21,
        "pool": [
            ("Mēnessoga Pārtika", "Groceries", 5, 75), ("Kafejnīca Miglas Spalva", "Cafe", 3, 8),
            ("Zilais Ritenis Transports", "Transport", 2, 14), ("Grāmatu Lapsa", "Shopping", 7, 45),
            ("Dzirksts Enerģija Demo", "Utilities", 35, 120), ("Mākoņputns Mobilais", "Telecom", 8, 28),
            ("Aptieka Kumelīte Paraugs", "Pharmacy", 4, 35), ("Restorāns Sudraba Mēness", "Restaurant", 15, 60),
            ("Taksi Ātrais Strazds", "Taxi", 6, 24), ("Kino Zvaigžņu Mirdzums", "Entertainment", 8, 20),
            ("Plūsmas Ligzda Mediji", "Subscription", 6, 14), ("Vītolu DUS Demo", "Fuel", 30, 75),
            ("Klīnika Alkšņu Strauts", "Health", 20, 80),
        ],
    },
    "LT": {
        "name": "Литва", "currency": "EUR", "language": "Lithuanian",
        "salary_label": "Atlyginimas", "employers": ["Pavyzdys Programinė Įranga UAB", "Bandomoji Mediena UAB"],
        "iban_length": 20,
        "pool": [
            ("Mėnulio Uoga Maistas", "Groceries", 5, 75), ("Kavinė Rūko Plunksna", "Cafe", 3, 8),
            ("Mėlynas Ratas Transportas", "Transport", 2, 14), ("Knygų Lapė", "Shopping", 7, 45),
            ("Žiežirba Energija Demo", "Utilities", 35, 120), ("Debesų Paukštis Mobilus", "Telecom", 8, 28),
            ("Vaistinė Ramunėlė", "Pharmacy", 4, 35), ("Restoranas Sidabrinis Mėnulis", "Restaurant", 15, 60),
            ("Taksi Greitasis Strazdas", "Taxi", 6, 24), ("Kinas Žvaigždžių Spindesys", "Entertainment", 8, 20),
            ("Srauto Lizdas Medija", "Subscription", 6, 14), ("Gluosnių Degalinė Demo", "Fuel", 30, 75),
            ("Klinika Alksnių Upelis", "Health", 20, 80),
        ],
    },
    "DE": {
        "name": "Германия", "currency": "EUR", "language": "German",
        "salary_label": "Gehalt", "employers": ["Muster Software GmbH", "Beispiel Werkzeuge GmbH"],
        "iban_length": 22,
        "pool": [
            ("Mondbeere Lebensmittel", "Groceries", 6, 95), ("Café Nebelfeder", "Cafe", 3, 9),
            ("Blaurad Verkehr", "Transport", 3, 20), ("Papierfuchs Bücher", "Shopping", 8, 55),
            ("Funkenflug Energie Demo", "Utilities", 50, 140), ("Wolkenhupf Mobilfunk", "Telecom", 10, 40),
            ("Apotheke zum Otter", "Pharmacy", 4, 35), ("Gasthaus Silbermond", "Restaurant", 18, 70),
            ("Taxi Schnellfink", "Taxi", 8, 30), ("Kino Sternenglanz", "Entertainment", 9, 22),
            ("Stromnest Medien", "Subscription", 6, 15), ("Weiden Tankstelle Demo", "Fuel", 35, 85),
            ("Praxis Erlenbach", "Health", 20, 90),
        ],
    },
    "PL": {
        "name": "Польша", "currency": "PLN", "language": "Polish",
        "salary_label": "Wynagrodzenie", "employers": ["Przykład Software Sp. z o.o.", "Wzór Meble Sp. z o.o."],
        "iban_length": 28,
        "pool": [
            ("Księżycowa Jagoda Spożywczy", "Groceries", 6, 90), ("Kawiarnia Mgielne Pióro", "Cafe", 3, 9),
            ("Niebieskie Koło Transport", "Transport", 2, 14), ("Papierowy Lis Książki", "Shopping", 8, 50),
            ("Iskierka Energia Demo", "Utilities", 40, 120), ("Chmurka Mobile", "Telecom", 8, 30),
            ("Apteka Pod Wydrą", "Pharmacy", 4, 35), ("Restauracja Srebrny Księżyc", "Restaurant", 15, 65),
            ("Taxi Szybki Zięba", "Taxi", 6, 25), ("Kino Gwiezdny Blask", "Entertainment", 8, 20),
            ("Gniazdo Strumienia Media", "Subscription", 6, 14), ("Stacja Wierzbowa Demo", "Fuel", 30, 80),
            ("Przychodnia Olchowy Potok", "Health", 20, 85),
        ],
    },
    "CH": {
        "name": "Швейцария", "currency": "CHF", "language": "German",
        "salary_label": "Lohn", "employers": ["Muster Uhren Demo AG", "Beispiel Treuhand AG"],
        "iban_length": 21,
        "pool": _GENERIC_POOL,
    },
    "US": {
        "name": "США", "currency": "USD", "language": "English",
        "salary_label": "Payroll", "employers": ["Example Dynamics Inc.", "Sample Logistics LLC"],
        "iban_length": 22,
        "pool": _GENERIC_POOL,
    },
    "SE": {
        "name": "Швеция", "currency": "SEK", "language": "Swedish",
        "salary_label": "Lön", "employers": ["Exempel Mjukvara AB", "Prov Snickeri AB"],
        "iban_length": 24,
        "pool": _GENERIC_POOL,
    },
    "CZ": {
        "name": "Чехия", "currency": "CZK", "language": "Czech",
        "salary_label": "Mzda", "employers": ["Příklad Software s.r.o.", "Vzorek Nábytek s.r.o."],
        "iban_length": 24,
        "pool": _GENERIC_POOL,
    },
}
