from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.common.money import (
    convert_currency,
    to_minor_units,
)

# 1. Load configuration

with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

num_transactions = config["generation"]["transactions"]
seed = config["generation"]["random_seed"]

rng = np.random.default_rng(seed)

source_path = Path(config["paths"]["source"])
txn_config = config["transactions"]

start_date = pd.Timestamp(txn_config["start_date"])
end_date = pd.Timestamp(txn_config["end_date"])

cross_border_probability = txn_config["cross_border_probability"]


# 2. Load source datasets

customers = pd.read_csv(
    source_path / "customers.csv",
    parse_dates=["registration_date"],
)

cards = pd.read_parquet(source_path / "cards.parquet")

merchants = pd.read_csv(
    source_path / "merchants.csv",
    parse_dates=["onboarding_date"],
)

fx_rates = pd.read_csv(
    source_path / "fx_rates.csv",
    dtype={"exchange_rate": str},
    parse_dates=["rate_date"],
)


# 3. Filter active records

active_customers = customers[customers["customer_status"] == "ACTIVE"]

active_cards = cards[cards["card_status"] == "ACTIVE"]

active_merchants = merchants[merchants["merchant_status"] == "ACTIVE"]


# 4. Join cards and customers

card_customers = active_cards.merge(
    active_customers,
    on="customer_id",
    how="inner",
    validate="many_to_one",
)

if card_customers.empty:
    raise ValueError("No eligible cards found")

if active_merchants.empty:
    raise ValueError("No eligible merchants found")


# 5. Create FX lookup dictionary

fx_lookup = {}

for row in fx_rates.itertuples(index=False):
    key = (
        row.rate_date,
        row.base_currency,
        row.quote_currency,
    )

    if key in fx_lookup:
        raise ValueError("Duplicate FX lookup key")

    fx_lookup[key] = (
        row.fx_rate_id,
        Decimal(row.exchange_rate),
    )


total_days = (end_date - start_date).days + 1

transactions = []

print("Starting transaction generation...")
print("Eligible cards:", len(card_customers))
print("Active merchants:", len(active_merchants))
print("FX lookup records:", len(fx_lookup))


# 6. Generate transactions

for i in range(1, num_transactions + 1):
    # Generate transaction date and time

    random_day = int(rng.integers(0, total_days))

    txn_date = start_date + pd.Timedelta(days=random_day)

    random_seconds = int(rng.integers(0, 86400))

    txn_timestamp = (txn_date + pd.Timedelta(seconds=random_seconds)).tz_localize("UTC")

    # Select eligible cards

    eligible_cards = card_customers[
        (card_customers["issued_date"] <= txn_date)
        & (card_customers["expiry_date"] > txn_date)
        & (card_customers["registration_date"] <= txn_date)
    ]

    if eligible_cards.empty:
        raise ValueError("No eligible cards for transaction date")

    card = eligible_cards.iloc[rng.integers(len(eligible_cards))]

    customer_country = card["country"]

    # Decide transaction type

    is_cross_border = rng.random() < cross_border_probability

    # Select eligible merchants

    eligible_merchants = active_merchants[
        active_merchants["onboarding_date"] <= txn_date
    ]

    if is_cross_border:
        merchant_pool = eligible_merchants[
            eligible_merchants["country"] != customer_country
        ]

        transaction_type = "CROSS_BORDER"

    else:
        merchant_pool = eligible_merchants[
            eligible_merchants["country"] == customer_country
        ]

        transaction_type = "DOMESTIC"

    if merchant_pool.empty:
        raise ValueError("No eligible merchants found")

    merchant = merchant_pool.iloc[rng.integers(len(merchant_pool))]

    # Determine currencies

    transaction_currency = merchant["currency"]
    billing_currency = card["card_currency"]

    # Generate purchase amount

    amount_major = Decimal(
        int(
            rng.integers(
                txn_config["min_amount_major"] * 100,
                txn_config["max_amount_major"] * 100 + 1,
            )
        )
    ) / Decimal(100)

    transaction_amount_minor = to_minor_units(
        amount_major,
        transaction_currency,
    )

    # Retrieve historical FX rate

    fx_key = (
        txn_date,
        transaction_currency,
        billing_currency,
    )

    if fx_key not in fx_lookup:
        raise ValueError(f"Missing FX rate: {fx_key}")

    fx_rate_id, exchange_rate = fx_lookup[fx_key]

    # Calculate customer billing amount

    billing_amount_minor = convert_currency(
        transaction_amount_minor,
        transaction_currency,
        billing_currency,
        exchange_rate,
    )

    if billing_amount_minor <= 0:
        raise ValueError("Invalid billing amount")

    # Create transaction record

    transaction = {
        "transaction_id": f"TXN{i:010d}",
        "transaction_timestamp": txn_timestamp,
        "customer_id": card["customer_id"],
        "card_id": card["card_id"],
        "merchant_id": merchant["merchant_id"],
        "issuing_bank_id": card["issuing_bank_id"],
        "acquiring_bank_id": merchant["acquiring_bank_id"],
        "customer_country": customer_country,
        "merchant_country": merchant["country"],
        "card_network": card["card_network"],
        "transaction_type": transaction_type,
        "transaction_currency": transaction_currency,
        "billing_currency": billing_currency,
        "transaction_amount_minor": transaction_amount_minor,
        "billing_amount_minor": billing_amount_minor,
        "fx_rate_id": fx_rate_id,
        "exchange_rate": exchange_rate,
        "payment_channel": str(
            rng.choice(
                ["ONLINE", "POS", "CONTACTLESS"],
                p=[0.50, 0.30, 0.20],
            )
        ),
    }

    transactions.append(transaction)

    if i % 1000 == 0:
        print(f"Generated {i}/{num_transactions} transactions")


# 7. Create DataFrame outside the loop

df = pd.DataFrame(transactions)

df = df.sort_values("transaction_timestamp").reset_index(drop=True)


# 8. Save Parquet file

output_path = source_path / "transactions.parquet"

df.to_parquet(
    output_path,
    engine="pyarrow",
    compression="snappy",
    index=False,
)


# 9. Display results

print("\nTransaction generation completed!")

print("Total transactions:", len(df))
print("Dataset shape:", df.shape)
print("Output path:", output_path)

print("\nTransaction type distribution:")
print(df["transaction_type"].value_counts())

print("\nCard network distribution:")
print(df["card_network"].value_counts())

print("\nPayment channel distribution:")
print(df["payment_channel"].value_counts())

print("\nSample transactions:")
print(df.head())

print("\nData types:")
print(df.dtypes)
