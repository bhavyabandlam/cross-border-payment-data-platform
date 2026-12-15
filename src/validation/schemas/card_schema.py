import pandas as pd
import pandera.pandas as pa

card_schema = pa.DataFrameSchema(
    {
        "card_id": pa.Column(
            str, pa.Check.str_matches(r"^CARD[0-9]{6}$"), unique=True, nullable=False
        ),
        "customer_id": pa.Column(str, pa.Check.str_matches(r"^CUST[0-9]{6}$")),
        "issuing_bank_id": pa.Column(str, pa.Check.str_matches(r"^BANK[0-9]{4}$")),
        "card_type": pa.Column(str, pa.Check.isin(["DEBIT", "CREDIT", "PREPAID"])),
        "card_network": pa.Column(str, pa.Check.isin(["MASTERCARD", "VISA"])),
        "card_currency": pa.Column(
            str,
            pa.Check.isin(
                ["INR", "USD", "GBP", "EUR", "JPY", "SGD", "AUD", "CAD", "AED"]
            ),
        ),
        "card_status": pa.Column(str, pa.Check.isin(["ACTIVE", "BLOCKED", "EXPIRED"])),
        "issued_date": pa.Column(pa.DateTime, coerce=True),
        "expiry_date": pa.Column(pa.DateTime, coerce=True),
    },
    checks=[
        pa.Check(
            lambda df: df["expiry_date"] > df["issued_date"],
            error="Expiry date must be after issued date",
        ),
        pa.Check(
            lambda df: df["issued_date"] <= pd.Timestamp("2026-01-01"),
            error="Issued date exceeds reference date",
        ),
    ],
    strict=True,
)
