from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

# Load configuration

with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)


seed = config["generation"]["random_seed"]

rng = np.random.default_rng(seed + 1)

source_path = Path(config["paths"]["source"])

settlement_config = config["settlement"]


# Financial calculation utility


def calculate_bps(amount_minor, basis_points):

    result = Decimal(int(amount_minor)) * Decimal(int(basis_points)) / Decimal(10000)

    return int(
        result.quantize(
            Decimal(1),
            rounding=ROUND_HALF_UP,
        )
    )


# Load transactions

transactions = pd.read_parquet(source_path / "transactions.parquet")


# Load authorizations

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


# Join transactions and authorizations

merged = transactions.merge(
    authorizations[
        [
            "transaction_id",
            "authorization_id",
            "authorization_timestamp",
            "authorization_status",
        ]
    ],
    on="transaction_id",
    how="outer",
    indicator=True,
    validate="one_to_one",
)

if not merged["_merge"].eq("both").all():
    raise ValueError("Missing transaction or authorization")


# Select approved transactions only

approved = merged[merged["authorization_status"] == "APPROVED"].copy()

if approved.empty:
    raise ValueError("No approved transactions")


# Load scenario probabilities

scenario_probabilities = settlement_config["scenario_probabilities"]

scenarios = list(scenario_probabilities.keys())

probabilities = list(scenario_probabilities.values())

expected_scenarios = {
    "MATCHED",
    "UNDER_SETTLED",
    "OVER_SETTLED",
    "MISSING",
    "DUPLICATE",
    "DELAYED",
}

if set(scenarios) != expected_scenarios:
    raise ValueError("Invalid settlement scenarios")

if not np.isclose(sum(probabilities), 1.0):
    raise ValueError("Scenario probabilities must sum to 1")


settlements = []

ground_truth = []

settlement_sequence = 1


print("Starting settlement generation...")

print("Total transactions:", len(transactions))

print("Approved transactions:", len(approved))


# Generate settlement records

for i, row in enumerate(
    approved.itertuples(index=False),
    start=1,
):
    scenario = str(
        rng.choice(
            scenarios,
            p=probabilities,
        )
    )

    gross_amount = int(row.transaction_amount_minor)

    # Calculate processing fee

    fee_bps = (
        settlement_config["cross_border_fee_bps"]
        if row.transaction_type == "CROSS_BORDER"
        else settlement_config["domestic_fee_bps"]
    )

    processing_fee = calculate_bps(
        gross_amount,
        fee_bps,
    )

    expected_net_amount = gross_amount - processing_fee

    if expected_net_amount <= 0:
        raise ValueError("Invalid expected settlement amount")

    # Determine settlement delay

    if scenario == "DELAYED":
        settlement_days = int(
            rng.integers(
                settlement_config["min_delayed_days"],
                settlement_config["max_delayed_days"] + 1,
            )
        )

    else:
        settlement_days = int(
            rng.integers(
                settlement_config["min_settlement_days"],
                settlement_config["max_settlement_days"] + 1,
            )
        )

    settlement_timestamp = row.authorization_timestamp + pd.Timedelta(
        days=settlement_days
    )

    # Calculate actual settlement amount

    discrepancy_amount = max(
        1,
        calculate_bps(
            expected_net_amount,
            settlement_config["discrepancy_bps"],
        ),
    )

    actual_net_amount = expected_net_amount

    if scenario == "UNDER_SETTLED":
        actual_net_amount = max(
            0,
            expected_net_amount - discrepancy_amount,
        )

    elif scenario == "OVER_SETTLED":
        actual_net_amount = expected_net_amount + discrepancy_amount

    # Determine number of settlement records

    if scenario == "MISSING":
        record_count = 0

    elif scenario == "DUPLICATE":
        record_count = 2

    else:
        record_count = 1

    # Store ground truth separately

    ground_truth.append(
        {
            "transaction_id": row.transaction_id,
            "expected_scenario": scenario,
            "settlement_currency": (row.transaction_currency),
            "expected_net_amount_minor": (expected_net_amount),
            "expected_record_count": 1,
            "generated_record_count": record_count,
            "generated_total_amount_minor": (actual_net_amount * record_count),
        }
    )

    # Generate actual settlement records

    for _ in range(record_count):
        settlement = {
            "settlement_id": (f"STL{settlement_sequence:010d}"),
            "transaction_id": row.transaction_id,
            "authorization_id": row.authorization_id,
            "settlement_timestamp": (settlement_timestamp),
            "acquiring_bank_id": row.acquiring_bank_id,
            "merchant_id": row.merchant_id,
            "settlement_currency": (row.transaction_currency),
            "gross_amount_minor": gross_amount,
            "processing_fee_minor": processing_fee,
            "net_settlement_amount_minor": (actual_net_amount),
            "settlement_status": "SETTLED",
        }

        settlements.append(settlement)

        settlement_sequence += 1

    if i % 1000 == 0:
        print(f"Processed {i}/{len(approved)} approved transactions")


# Create settlement DataFrame

df = pd.DataFrame(settlements)

df = df.sort_values("settlement_timestamp").reset_index(drop=True)


# Save actual settlement records

output_path = source_path / "settlements.parquet"

df.to_parquet(
    output_path,
    engine="pyarrow",
    compression="snappy",
    index=False,
)


# Save ground truth outside source data

ground_truth_path = source_path.parent / "ground_truth"

ground_truth_path.mkdir(
    parents=True,
    exist_ok=True,
)

truth_df = pd.DataFrame(ground_truth)

truth_df.to_parquet(
    ground_truth_path / "settlement_ground_truth.parquet",
    engine="pyarrow",
    compression="snappy",
    index=False,
)


# Display generation summary

print("\nSettlement generation completed!")

print("Approved transactions:", len(approved))

print("Settlement records:", len(df))

print("Dataset shape:", df.shape)

print(
    "Unique settled transactions:",
    df["transaction_id"].nunique(),
)

print("\nGenerated scenario distribution:")

print(truth_df["expected_scenario"].value_counts())

print("\nSettlement records by currency:")

print(df["settlement_currency"].value_counts())

print("\nSettlement output:", output_path)

print(
    "Ground truth output:",
    ground_truth_path / "settlement_ground_truth.parquet",
)

print("\nSample settlement records:")

print(df.head())
