import pandera.pandas as pa

from src.validation.schemas.bank_schema import COUNTRY_DETAILS

merchant_schema = pa.DataFrameSchema(
    {
        "merchant_id": pa.Column(
            str, pa.Check.str_matches(r"^MER[0-9]{6}$"), unique=True, nullable=False
        ),
        "merchant_name": pa.Column(
            str, pa.Check.str_matches(r".*\S.*"), nullable=False
        ),
        "country": pa.Column(str, pa.Check.isin(list(COUNTRY_DETAILS))),
        "currency": pa.Column(
            str,
            pa.Check.isin(
                ["INR", "USD", "GBP", "EUR", "JPY", "SGD", "AUD", "CAD", "AED"]
            ),
        ),
        "merchant_category": pa.Column(
            str,
            pa.Check.isin(
                [
                    "RETAIL",
                    "ECOMMERCE",
                    "TRAVEL",
                    "FOOD",
                    "GROCERY",
                    "HEALTHCARE",
                    "EDUCATION",
                    "ENTERTAINMENT",
                ]
            ),
        ),
        "acquiring_bank_id": pa.Column(
            str, pa.Check.str_matches(r"^BANK[0-9]{4}$"), nullable=False
        ),
        "merchant_status": pa.Column(
            str, pa.Check.isin(["ACTIVE", "INACTIVE", "SUSPENDED"])
        ),
        "onboarding_date": pa.Column(
            pa.DateTime,
            pa.Check.in_range(min_value="2021-01-01", max_value="2026-01-01"),
            coerce=True,
        ),
    },
    strict=True,
)
