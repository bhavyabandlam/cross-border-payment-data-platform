from pathlib import Path

import pandas as pd
import yaml
from pandera.errors import SchemaErrors

from src.validation.schemas.bank_schema import COUNTRY_DETAILS, bank_schema

# 1. Load configuration
with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)


# 2. Load bank dataset
source_path = Path(config["paths"]["source"])

df = pd.read_csv(source_path / "banks.csv")


# 3. Perform schema validation
try:
    validated_df = bank_schema.validate(df, lazy=True)

except SchemaErrors as error:
    print("Bank schema validation failed!")
    print(error.failure_cases)

    raise


# 4. Validate row count
expected_rows = config["generation"]["banks"]

if len(validated_df) != expected_rows:
    raise ValueError("Incorrect bank row count")


# 5. Validate country codes
expected_codes = validated_df["country"].map(
    {k: v[0] for k, v in COUNTRY_DETAILS.items()}
)

if not validated_df["country_code"].eq(expected_codes).all():
    raise ValueError("Country code mismatch")


# 6. Validate currencies
expected_currencies = validated_df["country"].map(
    {k: v[1] for k, v in COUNTRY_DETAILS.items()}
)

if not validated_df["currency"].eq(expected_currencies).all():
    raise ValueError("Currency mismatch")


# 7. Validate synthetic SWIFT country codes
swift_countries = validated_df["swift_code"].str[4:6]

if not swift_countries.eq(expected_codes).all():
    raise ValueError("SWIFT country code mismatch")


# 8. Display validation results
print("Bank schema validation passed!")
print("Total banks:", len(validated_df))
print("Row count validation passed!")
print("Country code validation passed!")
print("Currency consistency validation passed!")
print("SWIFT country code validation passed!")
print("All bank validation checks passed!")
