from pathlib import Path

import pandas as pd
import yaml
from pandera.errors import SchemaErrors

from src.validation.authorization_relationships import (
    validate_authorization_relationships,
)
from src.validation.schemas.authorization_schema import (
    authorization_schema,
)

with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)


source_path = Path(config["paths"]["source"])

auth_config = config["authorization"]

expected_rows = config["generation"]["transactions"]


# Load JSONL data

authorizations = pd.read_json(
    source_path / "authorizations.jsonl",
    lines=True,
    dtype={"response_code": str},
    convert_dates=False,
)


# Convert timestamp explicitly

authorizations["authorization_timestamp"] = pd.to_datetime(
    authorizations["authorization_timestamp"],
    utc=True,
    errors="raise",
)


# Load transaction data

transactions = pd.read_parquet(source_path / "transactions.parquet")


print("Starting authorization validation...")


# Schema validation

try:
    authorizations = authorization_schema.validate(
        authorizations,
        lazy=True,
    )

except SchemaErrors as error:
    print("\nAuthorization schema validation failed!")
    print(error.failure_cases.to_string(index=False))
    raise


print("Authorization schema validation passed!")


# Row count validation

if len(authorizations) != expected_rows:
    raise ValueError(
        f"Expected {expected_rows} authorizations, found {len(authorizations)}"
    )

print("Row count validation passed!")


# Relationship validation

validated = validate_authorization_relationships(
    authorizations,
    transactions,
    min_latency_ms=auth_config["min_latency_ms"],
    max_latency_ms=auth_config["max_latency_ms"],
)


# Calculate KPIs

approved_count = validated["authorization_status"].eq("APPROVED").sum()

declined_count = validated["authorization_status"].eq("DECLINED").sum()

approval_rate = (approved_count / len(validated)) * 100


print("\nAuthorization quality summary:")

print("Total transactions:", len(transactions))

print("Total authorizations:", len(validated))

print("Approved transactions:", approved_count)

print("Declined transactions:", declined_count)

print(f"Approval rate: {approval_rate:.2f}%")

print(
    "Average latency:",
    round(validated["response_latency_ms"].mean(), 2),
    "ms",
)

print(
    "P95 latency:",
    round(
        validated["response_latency_ms"].quantile(0.95),
        2,
    ),
    "ms",
)

print("\nAll authorization validation checks passed!")
