from itertools import product

import numpy as np
import pandas as pd
import pytest
from pandera.errors import SchemaErrors

from src.validation.fx_rules import validate_fx_rules
from src.validation.schemas.fx_schema import CURRENCIES, fx_schema

START_DATE = "2026-01-01"
END_DATE = "2026-01-02"


@pytest.fixture
def fx_data():

    usd_rates = {
        "USD": 1.0,
        "INR": 85.0,
        "GBP": 0.80,
        "EUR": 0.95,
        "JPY": 150.0,
        "SGD": 1.35,
        "AUD": 1.55,
        "CAD": 1.40,
        "AED": 3.6725,
    }

    records = []

    for date in pd.date_range(START_DATE, END_DATE):
        for base, quote in product(CURRENCIES, repeat=2):
            records.append(
                {
                    "fx_rate_id": f"FX{len(records) + 1:08d}",
                    "rate_date": date,
                    "base_currency": base,
                    "quote_currency": quote,
                    "exchange_rate": round(usd_rates[quote] / usd_rates[base], 10),
                    "rate_source": "SIMULATED",
                }
            )

    return pd.DataFrame(records)


# Test 1: Valid FX dataset
def test_valid_fx_data(fx_data):

    validated = fx_schema.validate(fx_data)

    validate_fx_rules(validated, START_DATE, END_DATE)

    assert len(validated) == 162


# Test 2: Negative exchange rate
def test_negative_rate(fx_data):

    fx_data.loc[0, "exchange_rate"] = -85.0

    with pytest.raises(SchemaErrors):
        fx_schema.validate(fx_data, lazy=True)


# Test 3: Zero exchange rate
def test_zero_rate(fx_data):

    fx_data.loc[0, "exchange_rate"] = 0.0

    with pytest.raises(SchemaErrors):
        fx_schema.validate(fx_data, lazy=True)


# Test 4: Infinite exchange rate
def test_infinite_rate(fx_data):

    fx_data.loc[0, "exchange_rate"] = np.inf

    with pytest.raises(SchemaErrors):
        fx_schema.validate(fx_data, lazy=True)


# Test 5: Invalid currency
def test_invalid_currency(fx_data):

    fx_data.loc[0, "base_currency"] = "ABC"

    with pytest.raises(SchemaErrors):
        fx_schema.validate(fx_data, lazy=True)


# Test 6: Duplicate composite key
def test_duplicate_composite_key(fx_data):

    duplicate = fx_data.iloc[[0]].copy()

    duplicate["fx_rate_id"] = "FX99999999"

    fx_data = pd.concat([fx_data, duplicate], ignore_index=True)

    with pytest.raises(SchemaErrors):
        fx_schema.validate(fx_data, lazy=True)


# Test 7: Missing currency pair
def test_missing_currency_pair(fx_data):

    fx_data = fx_data.drop(index=0)

    with pytest.raises(ValueError, match="Missing FX combinations"):
        validate_fx_rules(fx_data, START_DATE, END_DATE)


# Test 8: Invalid same-currency rate
def test_same_currency_rate(fx_data):

    mask = fx_data["base_currency"] == fx_data["quote_currency"]

    fx_data.loc[mask, "exchange_rate"] = 1.5

    with pytest.raises(ValueError, match="Invalid same-currency rate"):
        validate_fx_rules(fx_data, START_DATE, END_DATE)


# Test 9: Reciprocal mismatch
def test_reciprocal_mismatch(fx_data):

    mask = (fx_data["base_currency"] == "USD") & (fx_data["quote_currency"] == "INR")

    fx_data.loc[mask, "exchange_rate"] = 90.0

    with pytest.raises(ValueError, match="Reciprocal rate mismatch"):
        validate_fx_rules(fx_data, START_DATE, END_DATE)


# Test 10: Cross-rate mismatch
def test_cross_rate_mismatch(fx_data):

    forward = (fx_data["base_currency"] == "GBP") & (fx_data["quote_currency"] == "INR")

    reverse = (fx_data["base_currency"] == "INR") & (fx_data["quote_currency"] == "GBP")

    fx_data.loc[forward, "exchange_rate"] = 120.0

    fx_data.loc[reverse, "exchange_rate"] = 1 / 120

    with pytest.raises(ValueError, match="Cross-rate mismatch"):
        validate_fx_rules(fx_data, START_DATE, END_DATE)
