import pandas as pd
import pandera.pandas as pa

from src.validation.schemas.fx_schema import CURRENCIES

DISPUTE_STATUSES = [
    "OPEN",
    "UNDER_REVIEW",
    "CUSTOMER_WON",
    "MERCHANT_WON",
]

DISPUTE_REASONS = [
    "UNAUTHORIZED_TRANSACTION",
    "PRODUCT_NOT_RECEIVED",
    "DUPLICATE_CHARGE",
    "INCORRECT_AMOUNT",
    "PRODUCT_NOT_AS_DESCRIBED",
    "REFUND_NOT_PROCESSED",
]


def is_utc_timestamp(series):

    return (
        isinstance(series.dtype, pd.DatetimeTZDtype) and str(series.dtype.tz) == "UTC"
    )


dispute_schema = pa.DataFrameSchema(
    {
        "dispute_id": pa.Column(
            str,
            pa.Check.str_matches(r"^DSP[0-9]{10}$"),
            unique=True,
        ),
        "transaction_id": pa.Column(
            str,
            pa.Check.str_matches(r"^TXN[0-9]{10}$"),
            unique=True,
        ),
        "customer_id": pa.Column(
            str,
            pa.Check.str_matches(r"^CUST[0-9]{6}$"),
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
        "card_network": pa.Column(
            str,
            pa.Check.isin(["MASTERCARD", "VISA"]),
        ),
        "dispute_timestamp": pa.Column(
            None,
            pa.Check(
                is_utc_timestamp,
                error="Dispute timestamp must use UTC",
            ),
        ),
        "resolution_timestamp": pa.Column(
            None,
            pa.Check(
                is_utc_timestamp,
                error="Resolution timestamp must use UTC",
            ),
            nullable=True,
        ),
        "dispute_reason": pa.Column(
            str,
            pa.Check.isin(DISPUTE_REASONS),
        ),
        "dispute_status": pa.Column(
            str,
            pa.Check.isin(DISPUTE_STATUSES),
        ),
        "dispute_currency": pa.Column(
            str,
            pa.Check.isin(CURRENCIES),
        ),
        "original_amount_minor": pa.Column(
            int,
            pa.Check.gt(0),
        ),
        "previously_refunded_minor": pa.Column(
            int,
            pa.Check.ge(0),
        ),
        "dispute_amount_minor": pa.Column(
            int,
            pa.Check.gt(0),
        ),
        "chargeback_amount_minor": pa.Column(
            int,
            pa.Check.ge(0),
        ),
    },
    checks=[
        pa.Check(
            lambda df: (
                df["previously_refunded_minor"] + df["dispute_amount_minor"]
                <= df["original_amount_minor"]
            ),
            error="Dispute exceeds remaining balance",
        ),
        pa.Check(
            lambda df: (
                (
                    df["dispute_status"].eq("CUSTOMER_WON")
                    & df["chargeback_amount_minor"].eq(df["dispute_amount_minor"])
                )
                | (
                    df["dispute_status"].ne("CUSTOMER_WON")
                    & df["chargeback_amount_minor"].eq(0)
                )
            ),
            error="Invalid chargeback amount",
        ),
        pa.Check(
            lambda df: (
                df["dispute_status"]
                .isin(["CUSTOMER_WON", "MERCHANT_WON"])
                .eq(df["resolution_timestamp"].notna())
            ),
            error="Invalid resolution timestamp presence",
        ),
        pa.Check(
            lambda df: (
                df["resolution_timestamp"].isna()
                | (df["resolution_timestamp"] > df["dispute_timestamp"])
            ),
            error="Resolution must occur after dispute",
        ),
    ],
    strict=True,
)
