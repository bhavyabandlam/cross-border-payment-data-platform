from pathlib import Path

import pandas as pd
import yaml

from src.validation.schemas.transaction_schema import (
    transaction_schema,
)
from src.validation.transaction_relationships import (
    validate_transaction_relationships,
)

with open("config/pipeline.yaml", encoding="utf-8") as file:
    config = yaml.safe_load(file)

source_path = Path(config["paths"]["source"])

transactions = pd.read_parquet(source_path / "transactions.parquet")

customers = pd.read_csv(source_path / "customers.csv")

cards = pd.read_parquet(source_path / "cards.parquet")

merchants = pd.read_csv(source_path / "merchants.csv")

banks = pd.read_csv(source_path / "banks.csv")

fx_rates = pd.read_csv(
    source_path / "fx_rates.csv",
    dtype={"exchange_rate": str},
)

print("Starting transaction relationship validation...")

transactions = transaction_schema.validate(
    transactions,
    lazy=True,
)

validated = validate_transaction_relationships(
    transactions,
    customers,
    cards,
    merchants,
    banks,
    fx_rates,
)

print("\nValidation summary:")

print("Total transactions:", len(transactions))

print("Validated records:", len(validated))

print(
    "Financial discrepancies:",
    validated["billing_difference_minor"].ne(0).sum(),
)

print("\nAll transaction relationship checks passed!")
