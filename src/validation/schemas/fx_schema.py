import numpy as np
import pandera.pandas as pa

CURRENCIES = ["USD", "INR", "GBP", "EUR", "JPY", "SGD", "AUD", "CAD", "AED"]


fx_schema = pa.DataFrameSchema(
    {
        "fx_rate_id": pa.Column(
            str, pa.Check.str_matches(r"^FX[0-9]{8}$"), unique=True, nullable=False
        ),
        "rate_date": pa.Column(pa.DateTime, coerce=True, nullable=False),
        "base_currency": pa.Column(str, pa.Check.isin(CURRENCIES)),
        "quote_currency": pa.Column(str, pa.Check.isin(CURRENCIES)),
        "exchange_rate": pa.Column(
            float,
            checks=[pa.Check.gt(0), pa.Check(lambda s: np.isfinite(s))],
            coerce=True,
            nullable=False,
        ),
        "rate_source": pa.Column(str, pa.Check.isin(["SIMULATED"])),
    },
    unique=["rate_date", "base_currency", "quote_currency"],
    strict=True,
)
