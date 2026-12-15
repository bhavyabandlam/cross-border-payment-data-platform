from pathlib import Path

import numpy as np
import pandas as pd
import yaml

# Load configuration

with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)


seed = config["generation"]["random_seed"]

rng = np.random.default_rng(seed)

source_path = Path(config["paths"]["source"])

auth_config = config["authorization"]


# Load transaction dataset

transactions = pd.read_parquet(source_path / "transactions.parquet")

if transactions.empty:
    raise ValueError("Transaction dataset is empty")

if transactions["transaction_id"].isna().any():
    raise ValueError("Missing transaction IDs")

if not transactions["transaction_id"].is_unique:
    raise ValueError("Duplicate transaction IDs")


# Authorization response definitions

response_reasons = {
    "00": "APPROVED",
    "51": "INSUFFICIENT_FUNDS",
    "05": "DO_NOT_HONOR",
    "59": "SUSPECTED_FRAUD",
    "61": "EXCEEDS_LIMIT",
    "91": "ISSUER_UNAVAILABLE",
}


# Read configured probabilities

response_probabilities = auth_config["response_probabilities"]

response_codes = list(response_probabilities.keys())

probabilities = list(response_probabilities.values())

if set(response_codes) != set(response_reasons):
    raise ValueError("Invalid response codes")

if not np.isclose(sum(probabilities), 1.0):
    raise ValueError("Response probabilities must sum to 1")


authorizations = []

print("Starting authorization generation...")


# Generate authorization records

for i, row in enumerate(
    transactions.itertuples(index=False),
    start=1,
):
    response_code = str(
        rng.choice(
            response_codes,
            p=probabilities,
        )
    )

    authorization_status = "APPROVED" if response_code == "00" else "DECLINED"

    latency_ms = int(
        rng.integers(
            auth_config["min_latency_ms"],
            auth_config["max_latency_ms"] + 1,
        )
    )

    authorization_timestamp = row.transaction_timestamp + pd.Timedelta(
        milliseconds=latency_ms
    )

    authorized_amount_minor = (
        int(row.billing_amount_minor) if authorization_status == "APPROVED" else 0
    )

    authorization_code = f"A{i:010d}" if authorization_status == "APPROVED" else None

    authorization = {
        "authorization_id": f"AUTH{i:010d}",
        "transaction_id": row.transaction_id,
        "authorization_timestamp": (authorization_timestamp),
        "issuing_bank_id": row.issuing_bank_id,
        "card_network": row.card_network,
        "authorization_status": authorization_status,
        "response_code": response_code,
        "response_reason": response_reasons[response_code],
        "requested_amount_minor": int(row.billing_amount_minor),
        "authorized_amount_minor": (authorized_amount_minor),
        "authorization_currency": row.billing_currency,
        "authorization_code": authorization_code,
        "response_latency_ms": latency_ms,
    }

    authorizations.append(authorization)

    if i % 1000 == 0:
        print(f"Generated {i}/{len(transactions)} authorizations")


# Create DataFrame

df = pd.DataFrame(authorizations)


# Save as JSON Lines

output_path = source_path / "authorizations.jsonl"

df.to_json(
    output_path,
    orient="records",
    lines=True,
    date_format="iso",
    date_unit="ms",
    force_ascii=False,
)


# Display summary

print("\nAuthorization generation completed!")

print("Total authorizations:", len(df))

print("Dataset shape:", df.shape)

print("Output path:", output_path)

print("\nAuthorization status distribution:")

print(df["authorization_status"].value_counts())

print("\nResponse code distribution:")

print(df["response_code"].value_counts())

approval_rate = df["authorization_status"].eq("APPROVED").mean() * 100

print(f"\nApproval rate: {approval_rate:.2f}%")

print(
    "Average response latency:",
    round(df["response_latency_ms"].mean(), 2),
    "ms",
)

print("\nSample records:")

print(df.head())
