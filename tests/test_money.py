from decimal import Decimal

import pytest

from src.common.money import convert_currency, from_minor_units, to_minor_units


# Test 1: INR minor units
def test_inr_minor_units():
    assert to_minor_units(Decimal("100.50"), "INR") == 10050


# Test 2: USD minor units
def test_usd_minor_units():
    assert to_minor_units(Decimal("25.99"), "USD") == 2599


# Test 3: JPY minor units
def test_jpy_minor_units():
    assert to_minor_units(Decimal(500), "JPY") == 500


# Test 4: Convert minor units back
def test_from_minor_units():
    assert from_minor_units(10050, "INR") == Decimal("100.50")


# Test 5: USD to INR
def test_usd_to_inr():
    assert convert_currency(10000, "USD", "INR", Decimal(85)) == 850000


# Test 6: USD to JPY
def test_usd_to_jpy():
    assert convert_currency(10000, "USD", "JPY", Decimal(150)) == 15000


# Test 7: JPY to USD
def test_jpy_to_usd():
    assert convert_currency(15000, "JPY", "USD", Decimal("0.0066666667")) == 10000


# Test 8: Same currency conversion
def test_same_currency():
    assert convert_currency(50000, "INR", "INR", Decimal(1)) == 50000


# Test 9: Financial rounding
def test_rounding():
    assert to_minor_units(Decimal("10.125"), "USD") == 1013


# Test 10: Zero exchange rate
def test_zero_exchange_rate():
    with pytest.raises(ValueError):
        convert_currency(10000, "USD", "INR", Decimal(0))


# Test 11: Negative exchange rate
def test_negative_exchange_rate():
    with pytest.raises(ValueError):
        convert_currency(10000, "USD", "INR", Decimal(-85))


# Test 12: Infinite exchange rate
def test_infinite_exchange_rate():
    with pytest.raises(ValueError):
        convert_currency(10000, "USD", "INR", Decimal("Infinity"))


# Test 13: Unsupported currency
def test_unsupported_currency():
    with pytest.raises(KeyError):
        to_minor_units(Decimal(100), "ABC")


# Test 14: NaN exchange rate
def test_nan_exchange_rate():
    with pytest.raises(ValueError):
        convert_currency(10000, "USD", "INR", Decimal("NaN"))
