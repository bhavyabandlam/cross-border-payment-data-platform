import pandas as pd
import yaml

with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

df = pd.read_csv("data/source/customers.csv")

print(df.head())
expected_rows = config["generation"]["customers"]
actual_rows = len(df)

print("Expected rows:", expected_rows)
print("Actual rows:", actual_rows)

assert actual_rows == expected_rows, "Incorrect row count"
missing_values = df.isnull().sum()

print("\nMissing values:")
print(missing_values)

assert missing_values.sum() == 0, "Missing values detected"
duplicate_ids = df["customer_id"].duplicated().sum()

print("\nDuplicate customer IDs:", duplicate_ids)

assert duplicate_ids == 0, "Duplicate customer IDs detected"
valid_statuses = ["ACTIVE", "INACTIVE", "BLOCKED"]

invalid_statuses = df[~df["customer_status"].isin(valid_statuses)]

print("\nInvalid statuses:", len(invalid_statuses))

assert invalid_statuses.empty, "Invalid customer status detected"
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

expected_currency = df["country"].map(country_currency)

invalid_currency = df[df["currency"] != expected_currency]

print("\nCurrency mismatches:", len(invalid_currency))

assert invalid_currency.empty, "Currency mismatch detected"
dates = pd.to_datetime(df["registration_date"], errors="coerce")

invalid_dates = dates.isna().sum()

print("\nInvalid dates:", invalid_dates)

assert invalid_dates == 0, "Invalid registration dates"

valid_range = dates.between("2021-01-01", "2026-01-01")

assert valid_range.all(), "Registration date out of range"
print("\nAll customer validation checks passed!")
