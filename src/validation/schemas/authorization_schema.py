import pandas as pd
import pandera.pandas as pa

from src.validation.schemas.fx_schema import CURRENCIES

RESPONSE_REASONS = {
    "00": "APPROVED",
    "51": "INSUFFICIENT_FUNDS",
    "05": "DO_NOT_HONOR",
    "59": "SUSPECTED_FRAUD",
    "61": "EXCEEDS_LIMIT",
    "91": "ISSUER_UNAVAILABLE",
}


authorization_schema = pa.DataFrameSchema(
    {
        "authorization_id": pa.Column(
            str,
            pa.Check.str_matches(r"^AUTH[0-9]{10}$"),
            unique=True,
        ),
        "transaction_id": pa.Column(
            str,
            pa.Check.str_matches(r"^TXN[0-9]{10}$"),
            unique=True,
        ),
        "authorization_timestamp": pa.Column(
            None,
            pa.Check(
                lambda s: (
                    isinstance(s.dtype, pd.DatetimeTZDtype) and str(s.dtype.tz) == "UTC"
                ),
                error="Timestamp must use UTC",
            ),
        ),
        "issuing_bank_id": pa.Column(
            str,
            pa.Check.str_matches(r"^BANK[0-9]{4}$"),
        ),
        "card_network": pa.Column(
            str,
            pa.Check.isin(["MASTERCARD", "VISA"]),
        ),
        "authorization_status": pa.Column(
            str,
            pa.Check.isin(["APPROVED", "DECLINED"]),
        ),
        "response_code": pa.Column(
            str,
            pa.Check.isin(list(RESPONSE_REASONS)),
        ),
        "response_reason": pa.Column(
            str,
            pa.Check.isin(list(RESPONSE_REASONS.values())),
        ),
        "requested_amount_minor": pa.Column(
            int,
            pa.Check.gt(0),
        ),
        "authorized_amount_minor": pa.Column(
            int,
            pa.Check.ge(0),
        ),
        "authorization_currency": pa.Column(
            str,
            pa.Check.isin(CURRENCIES),
        ),
        "authorization_code": pa.Column(
            str,
            pa.Check.str_matches(r"^A[0-9]{10}$"),
            nullable=True,
        ),
        "response_latency_ms": pa.Column(
            int,
            pa.Check.gt(0),
        ),
    },
    strict=True,
)
