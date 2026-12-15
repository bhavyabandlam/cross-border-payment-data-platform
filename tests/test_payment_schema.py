import pandas as pd
import pandera.pandas as pa
import pytest

# Define payment schema
schema = pa.DataFrameSchema(
    {
        "transaction_id": pa.Column(str, unique=True),
        "amount": pa.Column(int, pa.Check.gt(0)),
    }
)


# Test 1: Valid transaction
def test_valid_transaction():

    df = pd.DataFrame({"transaction_id": ["TX001"], "amount": [1000]})

    result = schema.validate(df)

    assert len(result) == 1


# Test 2: Negative transaction
def test_negative_amount():

    df = pd.DataFrame({"transaction_id": ["TX002"], "amount": [-500]})

    with pytest.raises(pa.errors.SchemaError):
        schema.validate(df)


# Test 3: Duplicate transaction IDs
def test_duplicate_transaction():

    df = pd.DataFrame({"transaction_id": ["TX001", "TX001"], "amount": [1000, 2000]})

    with pytest.raises(pa.errors.SchemaError):
        schema.validate(df)
