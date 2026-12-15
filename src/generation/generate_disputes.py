from pathlib import Path

import numpy as np
import pandas as pd
import yaml

# 1. Load configuration

with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

source_path = Path(config["paths"]["source"])

dispute_config = config["dispute"]

seed = config["generation"]["random_seed"]

rng = np.random.default_rng(seed + 3)


# 2. Load source datasets

transactions = pd.read_parquet(source_path / "transactions.parquet")

settlements = pd.read_parquet(source_path / "settlements.parquet")

refunds = pd.read_csv(source_path / "refunds.csv")

authorizations = pd.read_json(
    source_path / "authorizations.jsonl",
    lines=True,
    dtype={"response_code": str},
    convert_dates=False,
)

refunds["refund_timestamp"] = pd.to_datetime(
    refunds["refund_timestamp"],
    utc=True,
    errors="raise",
    format="mixed",
)


# 3. Select approved transactions

approved = authorizations[authorizations["authorization_status"].eq("APPROVED")][
    ["transaction_id"]
]


# 4. Aggregate settlement records

settlement_ref = (
    settlements[settlements["settlement_status"].eq("SETTLED")]
    .groupby(
        "transaction_id",
        as_index=False,
    )
    .agg(
        latest_settlement_timestamp=(
            "settlement_timestamp",
            "max",
        )
    )
)


# 5. Aggregate completed refunds

completed_refunds = refunds[refunds["refund_status"].eq("COMPLETED")]

refund_summary = completed_refunds.groupby(
    "transaction_id",
    as_index=False,
).agg(
    total_refunded_minor=(
        "refund_amount_minor",
        "sum",
    ),
    latest_refund_timestamp=(
        "refund_timestamp",
        "max",
    ),
)


# 6. Join eligible transactions

eligible = transactions.merge(
    approved,
    on="transaction_id",
    how="inner",
    validate="one_to_one",
)

eligible = eligible.merge(
    settlement_ref,
    on="transaction_id",
    how="inner",
    validate="one_to_one",
)

eligible = eligible.merge(
    refund_summary,
    on="transaction_id",
    how="left",
    validate="one_to_one",
)


# 7. Handle transactions without refunds

eligible["total_refunded_minor"] = (
    eligible["total_refunded_minor"].fillna(0).astype("int64")
)


# 8. Calculate remaining disputable amount

eligible["disputable_amount_minor"] = (
    eligible["transaction_amount_minor"] - eligible["total_refunded_minor"]
)

if eligible["disputable_amount_minor"].lt(0).any():
    raise ValueError("Completed refunds exceed transaction amount")


# Exclude fully refunded transactions

eligible = eligible[eligible["disputable_amount_minor"].gt(0)].copy()


if eligible.empty:
    raise ValueError("No dispute-eligible transactions")


print("Dispute-eligible transactions:", len(eligible))


# 9. Randomly select disputes

probability = dispute_config["probability"]

if not 0 <= probability <= 1:
    raise ValueError("Invalid dispute probability")


selected = eligible[rng.random(len(eligible)) < probability].copy()


status_probabilities = dispute_config["status_probabilities"]

reason_probabilities = dispute_config["reason_probabilities"]


# 10. Generate dispute records

disputes = []

for i, row in enumerate(
    selected.itertuples(index=False),
    start=1,
):
    dispute_status = str(
        rng.choice(
            list(status_probabilities.keys()),
            p=list(status_probabilities.values()),
        )
    )

    dispute_reason = str(
        rng.choice(
            list(reason_probabilities.keys()),
            p=list(reason_probabilities.values()),
        )
    )

    # Remaining transaction balance

    disputable_amount = int(row.disputable_amount_minor)

    # Select a positive disputed amount

    dispute_amount = int(
        rng.integers(
            1,
            disputable_amount + 1,
        )
    )

    # Determine the reference timestamp

    reference_timestamp = row.latest_settlement_timestamp

    if pd.notna(row.latest_refund_timestamp):
        reference_timestamp = max(
            reference_timestamp,
            row.latest_refund_timestamp,
        )

    # Generate dispute timestamp

    dispute_days = int(
        rng.integers(
            dispute_config["min_dispute_days"],
            dispute_config["max_dispute_days"] + 1,
        )
    )

    dispute_timestamp = reference_timestamp + pd.Timedelta(days=dispute_days)

    # Generate resolution information

    resolution_timestamp = None

    chargeback_amount = 0

    if dispute_status in [
        "CUSTOMER_WON",
        "MERCHANT_WON",
    ]:
        resolution_days = int(
            rng.integers(
                dispute_config["min_resolution_days"],
                dispute_config["max_resolution_days"] + 1,
            )
        )

        resolution_timestamp = dispute_timestamp + pd.Timedelta(days=resolution_days)

    if dispute_status == "CUSTOMER_WON":
        chargeback_amount = dispute_amount

    # Create dispute record

    disputes.append(
        {
            "dispute_id": f"DSP{i:010d}",
            "transaction_id": row.transaction_id,
            "customer_id": row.customer_id,
            "merchant_id": row.merchant_id,
            "issuing_bank_id": row.issuing_bank_id,
            "acquiring_bank_id": row.acquiring_bank_id,
            "card_network": row.card_network,
            "dispute_timestamp": dispute_timestamp,
            "resolution_timestamp": resolution_timestamp,
            "dispute_reason": dispute_reason,
            "dispute_status": dispute_status,
            "dispute_currency": row.transaction_currency,
            "original_amount_minor": int(row.transaction_amount_minor),
            "previously_refunded_minor": int(row.total_refunded_minor),
            "dispute_amount_minor": dispute_amount,
            "chargeback_amount_minor": chargeback_amount,
        }
    )


# 11. Create DataFrame

if not disputes:
    raise ValueError("No dispute records generated")


df = pd.DataFrame(disputes)

df = df.sort_values("dispute_timestamp").reset_index(drop=True)


# 12. Save JSON Lines dataset

output_path = source_path / "disputes.jsonl"

df.to_json(
    output_path,
    orient="records",
    lines=True,
    date_format="iso",
    date_unit="ms",
    force_ascii=False,
)


# 13. Print generation summary

print("\nDispute generation completed!")

print("Total transactions:", len(transactions))

print("Eligible transactions:", len(eligible))

print("Total disputes:", len(df))

print("Dataset shape:", df.shape)

print("\nDispute status distribution:")

print(df["dispute_status"].value_counts())

print("\nDispute reason distribution:")

print(df["dispute_reason"].value_counts())

print("\nFinal chargeback amounts by currency:")

chargebacks = df[df["dispute_status"].eq("CUSTOMER_WON")]

print(chargebacks.groupby("dispute_currency")["chargeback_amount_minor"].sum())

print("\nOutput file:", output_path)

print("\nSample records:")

print(df.head())
