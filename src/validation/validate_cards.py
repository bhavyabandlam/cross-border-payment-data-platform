from pathlib import Path

import pandas as pd
import yaml

from src.validation.card_relationships import validate_card_relationships
from src.validation.schemas.bank_schema import bank_schema
from src.validation.schemas.card_schema import card_schema

# Load configuration
with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

source_path = Path(config["paths"]["source"])


# Load datasets
cards = pd.read_parquet(source_path / "cards.parquet")

customers = pd.read_csv(source_path / "customers.csv")

banks = pd.read_csv(source_path / "banks.csv")


# Validate schemas
cards = card_schema.validate(cards, lazy=True)
banks = bank_schema.validate(banks, lazy=True)

print("Card and bank schema validation passed!")


# Check customer primary key
if customers["customer_id"].isna().any():
    raise ValueError("Missing customer ID")

if customers["customer_id"].duplicated().any():
    raise ValueError("Duplicate customer ID")


# Validate row count
expected_rows = config["generation"]["cards"]

if len(cards) != expected_rows:
    raise ValueError("Incorrect card row count")

print("Card row count validation passed!")


# Validate relationships
merged = validate_card_relationships(cards, customers, banks)

print("Customer foreign key validation passed!")
print("Bank foreign key validation passed!")
print("Customer eligibility validation passed!")
print("Bank eligibility validation passed!")
print("Country consistency passed!")
print("Currency consistency passed!")
print("Date consistency passed!")
print("Card status consistency passed!")


# Display results
print("\nTotal cards:", len(cards))
print("Total customers:", len(customers))
print("Total banks:", len(banks))
print("Merged records:", len(merged))

print("\nAll card validation checks passed!")
