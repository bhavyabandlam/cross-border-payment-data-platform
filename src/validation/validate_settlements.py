from pathlib import Path

import pandas as pd
import yaml
from pandera.errors import SchemaErrors

from src.validation.schemas.settlement_schema import (
    settlement_schema,
)
from src.validation.settlement_relationships import (
    validate_settlement_relationships,
)

# Load configuration

with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)


source_path = Path(config["paths"]["source"])


# Load source datasets

settlements = pd.read_parquet(source_path / "settlements.parquet")

transactions = pd.read_parquet(source_path / "transactions.parquet")

authorizations = pd.read_json(
    source_path / "authorizations.jsonl",
    lines=True,
    dtype={"response_code": str},
    convert_dates=False,
)

authorizations["authorization_timestamp"] = pd.to_datetime(
    authorizations["authorization_timestamp"],
    utc=True,
    errors="raise",
)


print("Starting settlement validation...")


# 1. Schema validation

try:
    settlements = settlement_schema.validate(
        settlements,
        lazy=True,
    )

except SchemaErrors as error:
    print("\nSettlement schema validation failed!")

    print(error.failure_cases.to_string(index=False))

    raise


print("Settlement schema validation passed!")


if settlements.empty:
    raise ValueError("Settlement dataset is empty")


# 2. Relationship validation

validated = validate_settlement_relationships(
    settlements,
    transactions,
    authorizations,
)


# 3. Generate diagnostic statistics

approved = authorizations[authorizations["authorization_status"] == "APPROVED"]

approved_ids = set(approved["transaction_id"])

settled_ids = set(validated["transaction_id"])

missing_ids = approved_ids - settled_ids


# Identify repeated settlement transactions

settlement_counts = validated.groupby("transaction_id").size()

duplicate_transactions = settlement_counts[settlement_counts > 1]


# Calculate settlement duration

validated["settlement_delay_days"] = (
    validated["settlement_timestamp"] - validated["authorization_timestamp"]
).dt.total_seconds() / 86400


# Preliminary amount diagnostics

validated["reported_net_difference_minor"] = validated[
    "net_settlement_amount_minor"
] - (validated["gross_amount_minor"] - validated["processing_fee_minor"])


print("\nSettlement data quality summary:")

print(
    "Total transactions:",
    len(transactions),
)

print(
    "Approved transactions:",
    len(approved),
)

print(
    "Settlement records:",
    len(validated),
)

print(
    "Unique settled transactions:",
    len(settled_ids),
)

print(
    "Approved transactions without settlement:",
    len(missing_ids),
)

print(
    "Transactions with multiple settlements:",
    len(duplicate_transactions),
)

print(
    "Settlement records with amount differences:",
    validated["reported_net_difference_minor"].ne(0).sum(),
)

print(
    "Settlement records exceeding normal delay:",
    validated["settlement_delay_days"]
    .gt(config["settlement"]["max_settlement_days"])
    .sum(),
)

print("\nSettlement amounts by currency:")

currency_summary = validated.groupby("settlement_currency").agg(
    settlement_count=("settlement_id", "count"),
    gross_amount_minor=("gross_amount_minor", "sum"),
    processing_fee_minor=("processing_fee_minor", "sum"),
    net_amount_minor=("net_settlement_amount_minor", "sum"),
)

print(currency_summary.to_string())

print("\nAll settlement data quality checks passed!")

print("Financial discrepancies retained for reconciliation.")
