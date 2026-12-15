from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from faker import Faker

# 1. Load configuration
with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

num_customers = config["generation"]["customers"]
seed = config["generation"]["random_seed"]


# 2. Initialize random generators
fake = Faker()
fake.seed_instance(seed)

rng = np.random.default_rng(seed)


# 3. Define country and currency mapping
country_currency = {
    "India": "INR",
    "USA": "USD",
    "UK": "GBP",
    "Germany": "EUR",
    "France": "EUR",
    "Japan": "JPY",
    "Singapore": "SGD",
    "Australia": "AUD",
    "Canada": "CAD",
    "UAE": "AED",
}


# 4. Generate customer records
customers = []

for i in range(1, num_customers + 1):
    country = str(rng.choice(list(country_currency.keys())))

    customer = {
        "customer_id": f"CUST{i:06d}",
        "customer_name": fake.name(),
        "email": f"customer{i:06d}@example.com",
        "country": country,
        "currency": country_currency[country],
        "registration_date": fake.date_between(
            start_date=date(2021, 1, 1), end_date=date(2026, 1, 1)
        ),
        "customer_status": str(
            rng.choice(["ACTIVE", "INACTIVE", "BLOCKED"], p=[0.90, 0.08, 0.02])
        ),
    }

    customers.append(customer)


# 5. Convert records into DataFrame
df = pd.DataFrame(customers)


# 6. Create output directory
output_dir = Path(config["paths"]["source"])
output_dir.mkdir(parents=True, exist_ok=True)


# 7. Save customer dataset
output_path = output_dir / "customers.csv"

df.to_csv(output_path, index=False)


# 8. Display results
print("Customer generation completed!")
print("Total customers:", len(df))
print("Dataset shape:", df.shape)
print("Output path:", output_path)

print("\nSample records:")
print(df.head())

print("\nCustomer status distribution:")
print(df["customer_status"].value_counts())
