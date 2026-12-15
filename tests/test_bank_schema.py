import pandas as pd
import pytest
from pandera.errors import SchemaError, SchemaErrors

from src.validation.schemas.bank_schema import bank_schema


@pytest.fixture
def valid_bank():

    return pd.DataFrame(
        {
            "bank_id": ["BANK0001"],
            "bank_name": ["Synthetic Bank"],
            "country": ["India"],
            "country_code": ["IN"],
            "currency": ["INR"],
            "swift_code": ["TESTIN01XXX"],
            "bank_type": ["BOTH"],
            "bank_status": ["ACTIVE"],
        }
    )


def test_valid_bank(valid_bank):

    result = bank_schema.validate(valid_bank)

    assert len(result) == 1


def test_duplicate_bank_id(valid_bank):

    df = pd.concat([valid_bank, valid_bank], ignore_index=True)

    df.loc[1, "swift_code"] = "TESTIN02XXX"

    with pytest.raises(SchemaError):
        bank_schema.validate(df)


def test_invalid_currency(valid_bank):

    valid_bank.loc[0, "currency"] = "ABC"

    with pytest.raises(SchemaError):
        bank_schema.validate(valid_bank)


def test_invalid_bank_id(valid_bank):

    valid_bank.loc[0, "bank_id"] = "INVALID"

    with pytest.raises(SchemaError):
        bank_schema.validate(valid_bank)


def test_missing_bank_name(valid_bank):

    valid_bank.loc[0, "bank_name"] = None

    with pytest.raises(SchemaError):
        bank_schema.validate(valid_bank)


def test_invalid_swift_code(valid_bank):

    valid_bank.loc[0, "swift_code"] = "123"

    with pytest.raises(SchemaError):
        bank_schema.validate(valid_bank)


def test_invalid_bank_type(valid_bank):

    valid_bank.loc[0, "bank_type"] = "UNKNOWN"

    with pytest.raises(SchemaError):
        bank_schema.validate(valid_bank)


def test_unexpected_column(valid_bank):

    valid_bank["extra_column"] = "unexpected"

    with pytest.raises(SchemaErrors):
        bank_schema.validate(valid_bank)
