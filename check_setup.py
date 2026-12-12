from pathlib import Path

import pandas as pd
import duckdb
import yaml

# 1. Read configuration
with open("config/pipeline.yaml", "r", encoding="utf-8") as file:
    config = yaml.safe_load(file)

print("Project:", config["project"]["name"])
print("Environment:", config["project"]["environment"])
print("Target transactions:", config["generation"]["transactions"])

# 2. Create sample transaction data
df = pd.DataFrame({
    "transaction_id": ["TX001", "TX002", "TX003"],
    "amount": [1000, 2000, 3000]
})

print("\nSample data:")
print(df)

# 3. Create source directory if required
Path("data/source").mkdir(parents=True, exist_ok=True)

# 4. Store data in Parquet format
df.to_parquet("data/source/sample.parquet", index=False)

print("\nParquet file created successfully")

# 5. Connect to DuckDB
with duckdb.connect(":memory:") as conn:

    result = conn.execute("""
        SELECT
            COUNT(*) AS total_transactions,
            SUM(amount) AS total_amount
        FROM read_parquet('data/source/sample.parquet')
    """).fetchone()

# 6. Validate results
assert result == (3, 6000), "Verification failed"

print("Total transactions:", result[0])
print("Total amount:", result[1])

print("\nEnvironment verification successful!")