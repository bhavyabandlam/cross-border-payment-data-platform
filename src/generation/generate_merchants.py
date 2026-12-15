from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from faker import Faker

# 1. Load configuration
with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

num_merchants = config["generation"]["merchants"]
seed = config["generation"]["random_seed"]


# 2. Initialize random generators
fake = Faker()
fake.seed_instance(seed)

rng = np.random.default_rng(seed)


# 3. Load existing bank dataset
source_path = Path(config["paths"]["source"])

banks_df = pd.read_csv(source_path / "banks.csv")


# 4. Filter eligible acquiring banks
eligible_banks = banks_df[
    (banks_df["bank_status"] == "ACTIVE")
    & (banks_df["bank_type"].isin(["ACQUIRER", "BOTH"]))
]

if eligible_banks.empty:
    raise ValueError("No eligible acquiring banks found")


# 5. Define merchant categories
categories = [
    "RETAIL",
    "ECOMMERCE",
    "TRAVEL",
    "FOOD",
    "GROCERY",
    "HEALTHCARE",
    "EDUCATION",
    "ENTERTAINMENT",
]


# 6. Get available countries
countries = eligible_banks["country"].unique()


# 7. Generate merchant records
merchants = []

for i in range(1, num_merchants + 1):
    country = str(rng.choice(countries))

    country_banks = eligible_banks[eligible_banks["country"] == country]

    selected_index = rng.integers(len(country_banks))

    selected_bank = country_banks.iloc[selected_index]

    merchant = {
        "merchant_id": f"MER{i:06d}",
        "merchant_name": fake.company(),
        "country": country,
        "currency": selected_bank["currency"],
        "merchant_category": str(rng.choice(categories)),
        "acquiring_bank_id": selected_bank["bank_id"],
        "merchant_status": str(
            rng.choice(["ACTIVE", "INACTIVE", "SUSPENDED"], p=[0.90, 0.08, 0.02])
        ),
        "onboarding_date": fake.date_between(
            start_date=date(2021, 1, 1), end_date=date(2026, 1, 1)
        ),
    }

    merchants.append(merchant)


# 8. Convert into DataFrame
df = pd.DataFrame(merchants)


# 9. Save merchant dataset
output_path = source_path / "merchants.csv"

df.to_csv(output_path, index=False)


# 10. Display results
print("Merchant generation completed!")
print("Total merchants:", len(df))
print("Dataset shape:", df.shape)
print("Output path:", output_path)

print("\nSample merchants:")
print(df.head())

print("\nMerchants by country:")
print(df["country"].value_counts())

print("\nMerchants by category:")
print(df["merchant_category"].value_counts())

print("\nMerchants by acquiring bank:")
print(df["acquiring_bank_id"].value_counts())
