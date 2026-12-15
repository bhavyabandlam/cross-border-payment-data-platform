import pandera.pandas as pa

COUNTRY_DETAILS = {
    "India": ("IN", "INR"),
    "USA": ("US", "USD"),
    "UK": ("GB", "GBP"),
    "Germany": ("DE", "EUR"),
    "France": ("FR", "EUR"),
    "Japan": ("JP", "JPY"),
    "Singapore": ("SG", "SGD"),
    "Australia": ("AU", "AUD"),
    "Canada": ("CA", "CAD"),
    "UAE": ("AE", "AED"),
}


bank_schema = pa.DataFrameSchema(
    {
        "bank_id": pa.Column(
            str, pa.Check.str_matches(r"^BANK[0-9]{4}$"), unique=True, nullable=False
        ),
        "bank_name": pa.Column(str, pa.Check.str_matches(r".*\S.*"), nullable=False),
        "country": pa.Column(str, pa.Check.isin(list(COUNTRY_DETAILS))),
        "country_code": pa.Column(str, pa.Check.str_matches(r"^[A-Z]{2}$")),
        "currency": pa.Column(
            str,
            pa.Check.isin(
                ["INR", "USD", "GBP", "EUR", "JPY", "SGD", "AUD", "CAD", "AED"]
            ),
        ),
        "swift_code": pa.Column(
            str,
            pa.Check.str_matches(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$"),
            unique=True,
        ),
        "bank_type": pa.Column(str, pa.Check.isin(["ISSUER", "ACQUIRER", "BOTH"])),
        "bank_status": pa.Column(str, pa.Check.isin(["ACTIVE", "INACTIVE"])),
    },
    strict=True,
)
