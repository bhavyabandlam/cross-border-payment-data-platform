from decimal import ROUND_HALF_UP, Decimal

CURRENCY_DECIMALS = {
    "INR": 2,
    "USD": 2,
    "GBP": 2,
    "EUR": 2,
    "JPY": 0,
    "SGD": 2,
    "AUD": 2,
    "CAD": 2,
    "AED": 2,
}


def to_minor_units(amount: Decimal, currency: str) -> int:

    decimals = CURRENCY_DECIMALS[currency]

    multiplier = Decimal(10) ** decimals

    return int((amount * multiplier).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def from_minor_units(amount_minor: int, currency: str) -> Decimal:

    decimals = CURRENCY_DECIMALS[currency]

    return Decimal(amount_minor) / (Decimal(10) ** decimals)


def convert_currency(
    amount_minor: int, base_currency: str, quote_currency: str, exchange_rate: Decimal
) -> int:

    if not exchange_rate.is_finite() or exchange_rate <= 0:
        raise ValueError("Invalid exchange rate")

    amount_major = from_minor_units(amount_minor, base_currency)

    converted_amount = amount_major * exchange_rate

    return to_minor_units(converted_amount, quote_currency)
