from pathlib import Path

import pandas as pd
import yaml
from pandera.errors import SchemaErrors

from src.validation.dispute_relationships import (
    validate_dispute_relationships,
)
from src.validation.schemas.dispute_schema import (
    dispute_schema,
)

# 1. Load configuration

with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

source_path = Path(config["paths"]["source"])


# 2. Load source datasets

disputes = pd.read_json(
    source_path / "disputes.jsonl",
    lines=True,
    convert_dates=False,
)

transactions = pd.read_parquet(source_path / "transactions.parquet")

settlements = pd.read_parquet(source_path / "settlements.parquet")

refunds = pd.read_csv(source_path / "refunds.csv")

authorizations = pd.read_json(
    source_path / "authorizations.jsonl",
    lines=True,
    dtype={"response_code": str},
    convert_dates=False,
)


# 3. Convert timestamp columns

for column in [
    "dispute_timestamp",
    "resolution_timestamp",
]:
    disputes[column] = pd.to_datetime(
        disputes[column],
        utc=True,
        errors="raise",
        format="mixed",
    )


refunds["refund_timestamp"] = pd.to_datetime(
    refunds["refund_timestamp"],
    utc=True,
    errors="raise",
    format="mixed",
)


print("Starting dispute validation...")


# 4. Validate schema

try:
    disputes = dispute_schema.validate(
        disputes,
        lazy=True,
    )

except SchemaErrors as error:
    print("\nDispute schema validation failed!")

    print(error.failure_cases.to_string(index=False))

    raise


print("Dispute schema validation passed!")


if disputes.empty:
    raise ValueError("Dispute dataset is empty")


# 5. Validate relationships

validated = validate_dispute_relationships(
    disputes,
    transactions,
    authorizations,
    settlements,
    refunds,
)


# 6. Calculate dispute KPIs

total_disputes = len(validated)

customer_won = validated[validated["dispute_status"].eq("CUSTOMER_WON")]

merchant_won = validated[validated["dispute_status"].eq("MERCHANT_WON")]

resolved = validated[
    validated["dispute_status"].isin(["CUSTOMER_WON", "MERCHANT_WON"])
].copy()

unresolved = validated[validated["dispute_status"].isin(["OPEN", "UNDER_REVIEW"])]

dispute_rate = (validated["transaction_id"].nunique() / len(transactions)) * 100

resolution_rate = (len(resolved) / total_disputes) * 100

customer_win_rate = len(customer_won) / len(resolved) * 100 if len(resolved) > 0 else 0


# 7. Calculate resolution duration

resolved["resolution_days"] = (
    resolved["resolution_timestamp"] - resolved["dispute_timestamp"]
).dt.total_seconds() / 86400


# 8. Print validation summary

print("\nDispute validation summary:")

print("Total transactions:", len(transactions))

print("Total disputes:", total_disputes)

print("Customer won:", len(customer_won))

print("Merchant won:", len(merchant_won))

print("Resolved disputes:", len(resolved))

print("Unresolved disputes:", len(unresolved))

print(f"Dispute rate: {dispute_rate:.2f}%")

print(f"Resolution rate: {resolution_rate:.2f}%")

print(f"Customer win rate among resolved disputes: {customer_win_rate:.2f}%")

if not resolved.empty:
    print(
        "Average resolution duration:",
        round(
            resolved["resolution_days"].mean(),
            2,
        ),
        "days",
    )


print("\nDispute reason distribution:")

print(validated["dispute_reason"].value_counts())


print("\nFinal chargeback amounts by currency:")

chargeback_summary = customer_won.groupby("dispute_currency").agg(
    chargeback_count=("dispute_id", "count"),
    chargeback_amount_minor=(
        "chargeback_amount_minor",
        "sum",
    ),
)

print(chargeback_summary.to_string())


print("\nUnresolved disputed amounts by currency:")

exposure_summary = unresolved.groupby("dispute_currency").agg(
    unresolved_count=("dispute_id", "count"),
    disputed_amount_minor=(
        "dispute_amount_minor",
        "sum",
    ),
)

print(exposure_summary.to_string())


print("\nAll dispute validation checks passed!")
