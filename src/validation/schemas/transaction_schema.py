from decimal import Decimal

import pandas as pd
import pandera.pandas as pa

from src.validation.schemas.bank_schema import COUNTRY_DETAILS
from src.validation.schemas.fx_schema import CURRENCIES

transaction_schema = pa.DataFrameSchema(
    {
        "transaction_id": pa.Column(
            str,
            pa.Check.str_matches(r"^TXN[0-9]{10}$"),
            unique=True,
            nullable=False,
        ),
        "transaction_timestamp": pa.Column(
            pd.DatetimeTZDtype(unit="us", tz="UTC"),
            nullable=False,
        ),
        "customer_id": pa.Column(
            str,
            pa.Check.str_matches(r"^CUST[0-9]{6}$"),
        ),
        "card_id": pa.Column(
            str,
            pa.Check.str_matches(r"^CARD[0-9]{6}$"),
        ),
        "merchant_id": pa.Column(
            str,
            pa.Check.str_matches(r"^MER[0-9]{6}$"),
        ),
        "issuing_bank_id": pa.Column(
            str,
            pa.Check.str_matches(r"^BANK[0-9]{4}$"),
        ),
        "acquiring_bank_id": pa.Column(
            str,
            pa.Check.str_matches(r"^BANK[0-9]{4}$"),
        ),
        "customer_country": pa.Column(
            str,
            pa.Check.isin(list(COUNTRY_DETAILS)),
        ),
        "merchant_country": pa.Column(
            str,
            pa.Check.isin(list(COUNTRY_DETAILS)),
        ),
        "card_network": pa.Column(
            str,
            pa.Check.isin(["MASTERCARD", "VISA"]),
        ),
        "transaction_type": pa.Column(
            str,
            pa.Check.isin(["DOMESTIC", "CROSS_BORDER"]),
        ),
        "transaction_currency": pa.Column(
            str,
            pa.Check.isin(CURRENCIES),
        ),
        "billing_currency": pa.Column(
            str,
            pa.Check.isin(CURRENCIES),
        ),
        "transaction_amount_minor": pa.Column(
            int,
            pa.Check.gt(0),
        ),
        "billing_amount_minor": pa.Column(
            int,
            pa.Check.gt(0),
        ),
        "fx_rate_id": pa.Column(
            str,
            pa.Check.str_matches(r"^FX[0-9]{8}$"),
        ),
        "exchange_rate": pa.Column(
            object,
            pa.Check(
                lambda rate: (
                    isinstance(rate, Decimal) and rate.is_finite() and rate > 0
                ),
                element_wise=True,
                error="Invalid Decimal exchange rate",
            ),
        ),
        "payment_channel": pa.Column(
            str,
            pa.Check.isin(["ONLINE", "POS", "CONTACTLESS"]),
        ),
    },
    checks=[
        pa.Check(
            lambda df: (df["customer_country"] != df["merchant_country"]).eq(
                df["transaction_type"].eq("CROSS_BORDER")
            ),
            error="Transaction type and country mismatch",
        ),
        pa.Check(
            lambda df: df.loc[
                df["transaction_currency"] == df["billing_currency"],
                "exchange_rate",
            ].eq(Decimal(1)),
            error="Invalid same-currency exchange rate",
        ),
        pa.Check(
            lambda df: df.loc[
                df["transaction_currency"] == df["billing_currency"],
                "transaction_amount_minor",
            ].eq(
                df.loc[
                    df["transaction_currency"] == df["billing_currency"],
                    "billing_amount_minor",
                ]
            ),
            error="Same-currency amount mismatch",
        ),
    ],
    strict=True,
)
