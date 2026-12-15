import pandas as pd
import pandera.pandas as pa

from src.validation.schemas.fx_schema import CURRENCIES

settlement_schema = pa.DataFrameSchema(
    {
        "settlement_id": pa.Column(
            str,
            pa.Check.str_matches(r"^STL[0-9]{10}$"),
            unique=True,
        ),
        "transaction_id": pa.Column(
            str,
            pa.Check.str_matches(r"^TXN[0-9]{10}$"),
        ),
        "authorization_id": pa.Column(
            str,
            pa.Check.str_matches(r"^AUTH[0-9]{10}$"),
        ),
        "settlement_timestamp": pa.Column(
            None,
            pa.Check(
                lambda s: (
                    isinstance(s.dtype, pd.DatetimeTZDtype) and str(s.dtype.tz) == "UTC"
                ),
                error="Timestamp must use UTC",
            ),
        ),
        "acquiring_bank_id": pa.Column(
            str,
            pa.Check.str_matches(r"^BANK[0-9]{4}$"),
        ),
        "merchant_id": pa.Column(
            str,
            pa.Check.str_matches(r"^MER[0-9]{6}$"),
        ),
        "settlement_currency": pa.Column(
            str,
            pa.Check.isin(CURRENCIES),
        ),
        "gross_amount_minor": pa.Column(
            int,
            pa.Check.gt(0),
        ),
        "processing_fee_minor": pa.Column(
            int,
            pa.Check.ge(0),
        ),
        "net_settlement_amount_minor": pa.Column(
            int,
            pa.Check.ge(0),
        ),
        "settlement_status": pa.Column(
            str,
            pa.Check.isin(["SETTLED"]),
        ),
    },
    checks=[
        pa.Check(
            lambda df: df["processing_fee_minor"] < df["gross_amount_minor"],
            error="Processing fee must be below gross amount",
        ),
    ],
    strict=True,
)
