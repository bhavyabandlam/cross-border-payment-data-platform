from pathlib import Path

import numpy as np
import pandas as pd
import yaml

# Load configuration
with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

num_cards = config["generation"]["cards"]
seed = config["generation"]["random_seed"]

rng = np.random.default_rng(seed)

reference_date = pd.Timestamp("2026-01-01")

source_path = Path(config["paths"]["source"])


# Load existing datasets
customers = pd.read_csv(
    source_path / "customers.csv", parse_dates=["registration_date"]
)

banks = pd.read_csv(source_path / "banks.csv")


# Filter eligible customers
active_customers = customers[customers["customer_status"] == "ACTIVE"]


# Filter eligible issuing banks
issuing_banks = banks[
    (banks["bank_status"] == "ACTIVE") & (banks["bank_type"].isin(["ISSUER", "BOTH"]))
]


# Identify eligible customers
eligible_customers = active_customers[
    active_customers["country"].isin(issuing_banks["country"])
]

if eligible_customers.empty:
    raise ValueError("No eligible customers found")


# Generate payment cards
cards = []

for i in range(1, num_cards + 1):
    customer_index = rng.integers(len(eligible_customers))

    customer = eligible_customers.iloc[customer_index]

    country_banks = issuing_banks[
        (issuing_banks["country"] == customer["country"])
        & (issuing_banks["currency"] == customer["currency"])
    ]

    if country_banks.empty:
        raise ValueError("No matching issuing bank found")

    bank_index = rng.integers(len(country_banks))

    bank = country_banks.iloc[bank_index]

    registration_date = customer["registration_date"]

    available_days = (reference_date - registration_date).days

    issued_date = registration_date + pd.Timedelta(
        days=int(rng.integers(0, available_days + 1))
    )

    expiry_date = issued_date + pd.DateOffset(years=3)

    if expiry_date <= reference_date:
        card_status = "EXPIRED"
    else:
        card_status = str(rng.choice(["ACTIVE", "BLOCKED"], p=[0.97, 0.03]))

    card = {
        "card_id": f"CARD{i:06d}",
        "customer_id": customer["customer_id"],
        "issuing_bank_id": bank["bank_id"],
        "card_type": str(
            rng.choice(["DEBIT", "CREDIT", "PREPAID"], p=[0.60, 0.35, 0.05])
        ),
        "card_network": str(rng.choice(["MASTERCARD", "VISA"])),
        "card_currency": customer["currency"],
        "card_status": card_status,
        "issued_date": issued_date,
        "expiry_date": expiry_date,
    }

    cards.append(card)


# Create DataFrame
df = pd.DataFrame(cards)


# Save using PyArrow
output_path = source_path / "cards.parquet"

df.to_parquet(output_path, engine="pyarrow", compression="snappy", index=False)


# Display results
print("Card generation completed!")
print("Total cards:", len(df))
print("Dataset shape:", df.shape)
print("Output path:", output_path)

print("\nSample cards:")
print(df.head())

print("\nCard type distribution:")
print(df["card_type"].value_counts())

print("\nCard network distribution:")
print(df["card_network"].value_counts())

print("\nCard status distribution:")
print(df["card_status"].value_counts())

print("\nUnique cardholders:")
print(df["customer_id"].nunique())

print("\nDataset size in bytes:")
print(output_path.stat().st_size)
