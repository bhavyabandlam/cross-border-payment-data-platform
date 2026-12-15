from pathlib import Path

import pandas as pd
import yaml
from pandera.errors import SchemaErrors

from src.validation.refund_relationships import (
    validate_refund_relationships,
)
from src.validation.schemas.refund_schema import (
    refund_schema,
)

# 1. Load configuration

with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

source_path = Path(config["paths"]["source"])


# 2. Load datasets

refunds = pd.read_csv(source_path / "refunds.csv")

transactions = pd.read_parquet(source_path / "transactions.parquet")

settlements = pd.read_parquet(source_path / "settlements.parquet")

authorizations = pd.read_json(
    source_path / "authorizations.jsonl",
    lines=True,
    dtype={"response_code": str},
    convert_dates=False,
)


# 3. Convert refund timestamp

refunds["refund_timestamp"] = pd.to_datetime(
    refunds["refund_timestamp"],
    utc=True,
    errors="raise",
    format="mixed",
)


print("Starting refund validation...")


# 4. Validate schema

try:
    refunds = refund_schema.validate(
        refunds,
        lazy=True,
    )

except SchemaErrors as error:
    print("\nRefund schema validation failed!")

    print(error.failure_cases.to_string(index=False))

    raise


print("Refund schema validation passed!")


if refunds.empty:
    raise ValueError("Refund dataset is empty")


# 5. Validate relationships

validated = validate_refund_relationships(
    refunds,
    transactions,
    authorizations,
    settlements,
)


# 6. Calculate refund KPIs

total_refunds = len(validated)

completed = validated[validated["refund_status"].eq("COMPLETED")]

pending = validated[validated["refund_status"].eq("PENDING")]

failed = validated[validated["refund_status"].eq("FAILED")]

completion_rate = (len(completed) / total_refunds) * 100

transaction_refund_rate = (
    validated["transaction_id"].nunique() / len(transactions)
) * 100


# 7. Calculate refund processing interval

validated["refund_delay_days"] = (
    validated["refund_timestamp"] - validated["latest_settlement_timestamp"]
).dt.total_seconds() / 86400


# 8. Print summary

print("\nRefund validation summary:")

print("Total transactions:", len(transactions))

print("Total refunds:", total_refunds)

print("Completed refunds:", len(completed))

print("Pending refunds:", len(pending))

print("Failed refunds:", len(failed))

print(f"Refund completion rate: {completion_rate:.2f}%")

print(f"Transaction refund request rate: {transaction_refund_rate:.2f}%")

print(
    "Average refund initiation delay:",
    round(
        validated["refund_delay_days"].mean(),
        2,
    ),
    "days",
)

print("\nRefund type distribution:")

print(validated["refund_type"].value_counts())

print("\nRefund reason distribution:")

print(validated["refund_reason"].value_counts())

print("\nCompleted refund amounts by currency:")

currency_summary = completed.groupby("refund_currency").agg(
    refund_count=("refund_id", "count"),
    total_refunded_minor=(
        "refund_amount_minor",
        "sum",
    ),
)

print(currency_summary.to_string())

print("\nAll refund validation checks passed!")
