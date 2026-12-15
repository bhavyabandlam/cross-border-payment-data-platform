from pathlib import Path

import pandas as pd
import yaml
from pandera.errors import SchemaErrors

from src.validation.schemas.transaction_schema import (
    transaction_schema,
)

# Load configuration

with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)


source_path = Path(config["paths"]["source"])

expected_rows = config["generation"]["transactions"]

txn_config = config["transactions"]


# Load transaction dataset

df = pd.read_parquet(source_path / "transactions.parquet")

print("Starting transaction validation...")
print("Total records:", len(df))
print("Total columns:", len(df.columns))


# Validate schema

try:
    df = transaction_schema.validate(
        df,
        lazy=True,
    )

except SchemaErrors as error:
    print("\nTransaction schema validation failed!")
    print(error.failure_cases.to_string(index=False))
    raise

print("Transaction schema validation passed!")


# Validate row count

if len(df) != expected_rows:
    raise ValueError(f"Expected {expected_rows} records, found {len(df)}")

print("Row count validation passed!")


# Validate transaction date range

start_date = pd.Timestamp(
    txn_config["start_date"],
    tz="UTC",
)

end_date_exclusive = pd.Timestamp(
    txn_config["end_date"],
    tz="UTC",
) + pd.Timedelta(days=1)

valid_dates = (df["transaction_timestamp"] >= start_date) & (
    df["transaction_timestamp"] < end_date_exclusive
)

if not valid_dates.all():
    raise ValueError("Transactions outside configured date range")

print("Transaction date range validation passed!")


# Display data quality summary

print("\nData quality summary:")

print("Total transactions:", len(df))

print(
    "Unique transaction IDs:",
    df["transaction_id"].nunique(),
)

print(
    "Duplicate transaction IDs:",
    df["transaction_id"].duplicated().sum(),
)

print(
    "Total missing values:",
    df.isna().sum().sum(),
)

print("\nTransaction type distribution:")

print(df["transaction_type"].value_counts())

print("\nTransaction schema and basic business checks passed!")
