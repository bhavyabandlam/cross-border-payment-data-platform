from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

# 1. Load configuration

with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)


source_path = Path(config["paths"]["source"])

refund_config = config["refund"]

seed = config["generation"]["random_seed"]

rng = np.random.default_rng(seed + 2)


# 2. Load reference datasets

transactions = pd.read_parquet(source_path / "transactions.parquet")

settlements = pd.read_parquet(source_path / "settlements.parquet")

authorizations = pd.read_json(
    source_path / "authorizations.jsonl",
    lines=True,
    dtype={"response_code": str},
    convert_dates=False,
)


# 3. Identify approved transactions

approved = authorizations[authorizations["authorization_status"] == "APPROVED"][
    ["transaction_id"]
]


# 4. Find the latest settlement per transaction

settled_transactions = settlements.groupby(
    "transaction_id",
    as_index=False,
).agg(
    latest_settlement_timestamp=(
        "settlement_timestamp",
        "max",
    )
)


# 5. Identify refund-eligible transactions

eligible = transactions.merge(
    approved,
    on="transaction_id",
    how="inner",
    validate="one_to_one",
)

eligible = eligible.merge(
    settled_transactions,
    on="transaction_id",
    how="inner",
    validate="one_to_one",
)


if eligible.empty:
    raise ValueError("No refund-eligible transactions")


print("Eligible transactions:", len(eligible))


# 6. Randomly select transactions for refunds

refund_probability = refund_config["probability"]

if not 0 <= refund_probability <= 1:
    raise ValueError("Invalid refund probability")


selected = eligible[rng.random(len(eligible)) < refund_probability].copy()


# 7. Prepare refund categories

type_probabilities = refund_config["type_probabilities"]

status_probabilities = refund_config["status_probabilities"]

refund_reasons = [
    "PRODUCT_RETURN",
    "ORDER_CANCELLED",
    "DAMAGED_PRODUCT",
    "SERVICE_NOT_PROVIDED",
    "CUSTOMER_REQUEST",
    "BILLING_ERROR",
]


# 8. Generate refund records

refunds = []

for i, row in enumerate(
    selected.itertuples(index=False),
    start=1,
):
    refund_type = str(
        rng.choice(
            list(type_probabilities.keys()),
            p=list(type_probabilities.values()),
        )
    )

    refund_status = str(
        rng.choice(
            list(status_probabilities.keys()),
            p=list(status_probabilities.values()),
        )
    )

    original_amount = int(row.transaction_amount_minor)

    # Calculate refund amount

    if refund_type == "FULL":
        refund_amount = original_amount

    else:
        percentage = int(
            rng.integers(
                refund_config["min_partial_percentage"],
                refund_config["max_partial_percentage"] + 1,
            )
        )

        calculated_amount = (
            Decimal(original_amount) * Decimal(percentage) / Decimal(100)
        )

        refund_amount = int(
            calculated_amount.quantize(
                Decimal(1),
                rounding=ROUND_HALF_UP,
            )
        )

        refund_amount = max(
            1,
            min(refund_amount, original_amount - 1),
        )

    # Generate refund timestamp

    refund_days = int(
        rng.integers(
            refund_config["min_refund_days"],
            refund_config["max_refund_days"] + 1,
        )
    )

    refund_timestamp = row.latest_settlement_timestamp + pd.Timedelta(days=refund_days)

    # Create refund record

    refunds.append(
        {
            "refund_id": f"REF{i:010d}",
            "transaction_id": row.transaction_id,
            "merchant_id": row.merchant_id,
            "customer_id": row.customer_id,
            "refund_timestamp": refund_timestamp,
            "refund_type": refund_type,
            "refund_reason": str(rng.choice(refund_reasons)),
            "refund_currency": (row.transaction_currency),
            "original_amount_minor": original_amount,
            "refund_amount_minor": refund_amount,
            "refund_status": refund_status,
        }
    )


# 9. Create refund DataFrame

if not refunds:
    raise ValueError("No refund records generated")


df = pd.DataFrame(refunds)

df = df.sort_values("refund_timestamp").reset_index(drop=True)


# 10. Save CSV dataset

output_path = source_path / "refunds.csv"

df.to_csv(
    output_path,
    index=False,
)


# 11. Print generation summary

print("\nRefund generation completed!")

print("Total transactions:", len(transactions))

print("Eligible transactions:", len(eligible))

print("Total refunds:", len(df))

print("Dataset shape:", df.shape)

print("\nRefund type distribution:")

print(df["refund_type"].value_counts())

print("\nRefund status distribution:")

print(df["refund_status"].value_counts())

print("\nRefund currency distribution:")

print(df["refund_currency"].value_counts())

print("\nCompleted refund amounts by currency:")

completed = df[df["refund_status"] == "COMPLETED"]

print(completed.groupby("refund_currency")["refund_amount_minor"].sum())

print("\nOutput file:", output_path)

print("\nSample records:")

print(df.head())
