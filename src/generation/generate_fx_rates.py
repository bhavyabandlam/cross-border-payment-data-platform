from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

# 1. Load configuration
with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

seed = config["generation"]["random_seed"]

rng = np.random.default_rng(seed)

source_path = Path(config["paths"]["source"])

fx_config = config["fx"]


# 2. Initial simulated rates
# Currency units per 1 USD
usd_rates = {
    "USD": 1.00,
    "INR": 85.00,
    "GBP": 0.80,
    "EUR": 0.95,
    "JPY": 150.00,
    "SGD": 1.35,
    "AUD": 1.55,
    "CAD": 1.40,
    "AED": 3.6725,
}

currencies = list(usd_rates.keys())


# 3. Generate date range
dates = pd.date_range(
    start=fx_config["start_date"], end=fx_config["end_date"], freq="D"
)

volatility = fx_config["daily_volatility"]


# 4. Generate FX records
fx_records = []

rate_id = 1

for rate_date in dates:
    # Simulate daily exchange rate movement
    for currency in currencies:
        # USD is our reference currency.
        # AED is kept fixed for this simulation.
        if currency in ["USD", "AED"]:
            continue

        daily_change = rng.normal(loc=0, scale=volatility)

        usd_rates[currency] *= np.exp(daily_change)

    # Generate every currency combination
    for base, quote in product(currencies, repeat=2):
        exchange_rate = usd_rates[quote] / usd_rates[base]

        record = {
            "fx_rate_id": f"FX{rate_id:08d}",
            "rate_date": rate_date.strftime("%Y-%m-%d"),
            "base_currency": base,
            "quote_currency": quote,
            "exchange_rate": round(exchange_rate, 10),
            "rate_source": "SIMULATED",
        }

        fx_records.append(record)

        rate_id += 1


# 5. Create DataFrame
df = pd.DataFrame(fx_records)


# 6. Save dataset
source_path.mkdir(parents=True, exist_ok=True)

output_path = source_path / "fx_rates.csv"

df.to_csv(output_path, index=False)


# 7. Display results
print("FX rate generation completed!")

print("Total FX records:", len(df))

print("Dataset shape:", df.shape)

print("Total currencies:", len(currencies))

print("Total days:", len(dates))

print("Output path:", output_path)


print("\nSample FX records:")
print(df.head(10))


print("\nUSD to INR historical rates:")

usd_inr = df[(df["base_currency"] == "USD") & (df["quote_currency"] == "INR")]

print(usd_inr.head(10))


print("\nRecords per date:")

print(df.groupby("rate_date").size().head())
