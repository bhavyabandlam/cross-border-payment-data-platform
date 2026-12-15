from pathlib import Path

import pandas as pd
import yaml

from src.validation.fx_rules import validate_fx_rules
from src.validation.schemas.fx_schema import CURRENCIES, fx_schema

# Load configuration
with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

source_path = Path(config["paths"]["source"])

fx_config = config["fx"]


# Load FX dataset
df = pd.read_csv(source_path / "fx_rates.csv")


# Validate schema
df = fx_schema.validate(df, lazy=True)

print("FX schema validation passed!")


# Calculate expected record count
expected_dates = pd.date_range(
    start=fx_config["start_date"], end=fx_config["end_date"], freq="D"
)

expected_rows = len(expected_dates) * len(CURRENCIES) ** 2

if len(df) != expected_rows:
    raise ValueError("Incorrect FX row count")

print("FX row count validation passed!")


# Validate business rules
validate_fx_rules(
    df, start_date=fx_config["start_date"], end_date=fx_config["end_date"]
)

print("Composite key validation passed!")
print("Date coverage validation passed!")
print("Currency pair completeness passed!")
print("Same-currency validation passed!")
print("Reciprocal consistency passed!")
print("Cross-rate consistency passed!")


# Display results
print("\nTotal FX records:", len(df))

print("Total currencies:", len(CURRENCIES))

print("Total dates:", df["rate_date"].nunique())

print("\nAll FX validation checks passed!")
