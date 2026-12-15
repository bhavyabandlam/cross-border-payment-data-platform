from pathlib import Path

import pandas as pd
import yaml

from src.validation.merchant_relationships import validate_merchant_relationships
from src.validation.schemas.bank_schema import bank_schema
from src.validation.schemas.merchant_schema import merchant_schema

# Load configuration
with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

source_path = Path(config["paths"]["source"])


# Load datasets
merchants = pd.read_csv(source_path / "merchants.csv")
banks = pd.read_csv(source_path / "banks.csv")


# Schema validation
merchants = merchant_schema.validate(merchants, lazy=True)

banks = bank_schema.validate(banks, lazy=True)

print("Merchant and bank schema validation passed!")


# Row count validation
expected_rows = config["generation"]["merchants"]

if len(merchants) != expected_rows:
    raise ValueError("Incorrect merchant row count")

print("Merchant row count validation passed!")


# Relationship validation
merged = validate_merchant_relationships(merchants, banks)

print("Foreign key validation passed!")
print("Country consistency passed!")
print("Currency consistency passed!")
print("Bank eligibility validation passed!")


# Display results
print("\nTotal merchants:", len(merchants))
print("Total banks:", len(banks))
print("Merged records:", len(merged))
print("All merchant validation checks passed!")
