from pathlib import Path

import numpy as np
import pandas as pd
import yaml

# Load configuration
with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

num_banks = config["generation"]["banks"]
seed = config["generation"]["random_seed"]

rng = np.random.default_rng(seed)


# Country information
countries = {
    "India": ("IN", "INR"),
    "USA": ("US", "USD"),
    "UK": ("GB", "GBP"),
    "Germany": ("DE", "EUR"),
    "France": ("FR", "EUR"),
    "Japan": ("JP", "JPY"),
    "Singapore": ("SG", "SGD"),
    "Australia": ("AU", "AUD"),
    "Canada": ("CA", "CAD"),
    "UAE": ("AE", "AED"),
}


# Synthetic bank names
bank_names = [
    "Global Trust",
    "Pacific Finance",
    "United Capital",
    "Prime Financial",
    "International Credit",
    "Digital Commerce",
    "Continental Finance",
    "Metro Capital",
    "National Trust",
    "Universal Credit",
]


# Generate bank records
banks = []

country_list = list(countries.keys())

for i in range(1, num_banks + 1):
    country = country_list[(i - 1) % len(country_list)]

    country_code, currency = countries[country]

    name = str(rng.choice(bank_names))

    bank = {
        "bank_id": f"BANK{i:04d}",
        "bank_name": f"{name} Bank {i}",
        "country": country,
        "country_code": country_code,
        "currency": currency,
        "swift_code": f"TEST{country_code}{i:02d}XXX",
        "bank_type": "BOTH",
        "bank_status": "ACTIVE",
    }

    banks.append(bank)


# Convert records into DataFrame
df = pd.DataFrame(banks)


# Save dataset
output_dir = Path(config["paths"]["source"])

output_dir.mkdir(parents=True, exist_ok=True)

output_path = output_dir / "banks.csv"

df.to_csv(output_path, index=False)


# Display results
print("Bank generation completed!")
print("Total banks:", len(df))
print("Dataset shape:", df.shape)
print("Output path:", output_path)

print("\nSample records:")
print(df.head())

print("\nBanks by country:")
print(df["country"].value_counts())
