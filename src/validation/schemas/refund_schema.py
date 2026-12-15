import pandas as pd
import pandera.pandas as pa

from src.validation.schemas.fx_schema import CURRENCIES

refund_schema = pa.DataFrameSchema(
    {
        "refund_id": pa.Column(
            str,
            pa.Check.str_matches(r"^REF[0-9]{10}$"),
            unique=True,
        ),
        "transaction_id": pa.Column(
            str,
            pa.Check.str_matches(r"^TXN[0-9]{10}$"),
        ),
        "merchant_id": pa.Column(
            str,
            pa.Check.str_matches(r"^MER[0-9]{6}$"),
        ),
        "customer_id": pa.Column(
            str,
            pa.Check.str_matches(r"^CUST[0-9]{6}$"),
        ),
        "refund_timestamp": pa.Column(
            None,
            pa.Check(
                lambda s: (
                    isinstance(s.dtype, pd.DatetimeTZDtype) and str(s.dtype.tz) == "UTC"
                ),
                error="Refund timestamp must use UTC",
            ),
        ),
        "refund_type": pa.Column(
            str,
            pa.Check.isin(["FULL", "PARTIAL"]),
        ),
        "refund_reason": pa.Column(
            str,
            pa.Check.isin(
                [
                    "PRODUCT_RETURN",
                    "ORDER_CANCELLED",
                    "DAMAGED_PRODUCT",
                    "SERVICE_NOT_PROVIDED",
                    "CUSTOMER_REQUEST",
                    "BILLING_ERROR",
                ]
            ),
        ),
        "refund_currency": pa.Column(
            str,
            pa.Check.isin(CURRENCIES),
        ),
        "original_amount_minor": pa.Column(
            int,
            pa.Check.gt(0),
        ),
        "refund_amount_minor": pa.Column(
            int,
            pa.Check.gt(0),
        ),
        "refund_status": pa.Column(
            str,
            pa.Check.isin(["COMPLETED", "PENDING", "FAILED"]),
        ),
    },
    checks=[
        pa.Check(
            lambda df: df["refund_amount_minor"] <= df["original_amount_minor"],
            error="Refund exceeds original amount",
        ),
        pa.Check(
            lambda df: (
                df["refund_type"].ne("FULL")
                | df["refund_amount_minor"].eq(df["original_amount_minor"])
            ),
            error="Invalid full refund amount",
        ),
        pa.Check(
            lambda df: (
                df["refund_type"].ne("PARTIAL")
                | df["refund_amount_minor"].lt(df["original_amount_minor"])
            ),
            error="Invalid partial refund amount",
        ),
    ],
    strict=True,
)
