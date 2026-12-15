import numpy as np
import pandas as pd

from src.validation.schemas.fx_schema import CURRENCIES


def validate_fx_rules(df: pd.DataFrame, start_date: str, end_date: str) -> None:

    # 1. Expected dates
    expected_dates = pd.date_range(start=start_date, end=end_date, freq="D")

    # 2. Expected currency combinations
    expected_keys = pd.MultiIndex.from_product(
        [expected_dates, CURRENCIES, CURRENCIES],
        names=["rate_date", "base_currency", "quote_currency"],
    )

    # 3. Actual currency combinations
    actual_keys = pd.MultiIndex.from_frame(
        df[["rate_date", "base_currency", "quote_currency"]]
    )

    # 4. Check duplicate combinations
    if actual_keys.has_duplicates:
        raise ValueError("Duplicate FX composite key")

    # 5. Check missing combinations
    missing_keys = expected_keys.difference(actual_keys)

    if len(missing_keys) > 0:
        raise ValueError(f"Missing FX combinations: {len(missing_keys)}")

    # 6. Check unexpected combinations
    unexpected_keys = actual_keys.difference(expected_keys)

    if len(unexpected_keys) > 0:
        raise ValueError("Unexpected FX combinations")

    # 7. Same-currency rates must equal 1
    same_currency = df[df["base_currency"] == df["quote_currency"]]

    if not np.allclose(same_currency["exchange_rate"], 1.0, rtol=0, atol=1e-10):
        raise ValueError("Invalid same-currency rate")

    # 8. Create reverse exchange rates
    reverse = df[
        ["rate_date", "base_currency", "quote_currency", "exchange_rate"]
    ].rename(
        columns={
            "base_currency": "quote_currency",
            "quote_currency": "base_currency",
            "exchange_rate": "reverse_rate",
        }
    )

    # 9. Self join
    merged = df.merge(
        reverse,
        on=["rate_date", "base_currency", "quote_currency"],
        how="left",
        validate="one_to_one",
    )

    # 10. Reciprocal consistency
    products = merged["exchange_rate"] * merged["reverse_rate"]

    if not np.allclose(products, 1.0, rtol=0, atol=1e-6):
        raise ValueError("Reciprocal rate mismatch")

    # 11. Cross-rate consistency
    usd_reference = df[df["base_currency"] == "USD"].pivot(
        index="rate_date", columns="quote_currency", values="exchange_rate"
    )

    for base in CURRENCIES:
        for quote in CURRENCIES:
            actual = df[
                (df["base_currency"] == base) & (df["quote_currency"] == quote)
            ].set_index("rate_date")["exchange_rate"]

            expected = usd_reference[quote] / usd_reference[base]

            actual = actual.reindex(expected.index)

            if not np.allclose(actual, expected, rtol=1e-6, atol=1e-10):
                raise ValueError(f"Cross-rate mismatch: {base}/{quote}")
