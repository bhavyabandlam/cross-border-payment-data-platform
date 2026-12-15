import pandas as pd
import pytest

from src.validation.merchant_relationships import validate_merchant_relationships


@pytest.fixture
def banks():

    return pd.DataFrame(
        {
            "bank_id": ["BANK0001", "BANK0002"],
            "country": ["India", "USA"],
            "currency": ["INR", "USD"],
            "bank_status": ["ACTIVE", "ACTIVE"],
            "bank_type": ["BOTH", "ACQUIRER"],
        }
    )


@pytest.fixture
def merchants():

    return pd.DataFrame(
        {
            "merchant_id": ["MER000001"],
            "acquiring_bank_id": ["BANK0001"],
            "country": ["India"],
            "currency": ["INR"],
        }
    )


# Test 1: Valid relationship
def test_valid_relationship(merchants, banks):

    result = validate_merchant_relationships(merchants, banks)

    assert len(result) == 1


# Test 2: Invalid foreign key
def test_invalid_foreign_key(merchants, banks):

    merchants.loc[0, "acquiring_bank_id"] = "BANK9999"

    with pytest.raises(ValueError, match="Invalid foreign key"):
        validate_merchant_relationships(merchants, banks)


# Test 3: Country mismatch
def test_country_mismatch(merchants, banks):

    merchants.loc[0, "country"] = "Japan"

    with pytest.raises(ValueError, match="Country mismatch"):
        validate_merchant_relationships(merchants, banks)


# Test 4: Currency mismatch
def test_currency_mismatch(merchants, banks):

    merchants.loc[0, "currency"] = "USD"

    with pytest.raises(ValueError, match="Currency mismatch"):
        validate_merchant_relationships(merchants, banks)


# Test 5: Inactive acquiring bank
def test_inactive_bank(merchants, banks):

    banks.loc[0, "bank_status"] = "INACTIVE"

    with pytest.raises(ValueError, match="Inactive acquiring bank"):
        validate_merchant_relationships(merchants, banks)


# Test 6: Invalid bank type
def test_invalid_bank_type(merchants, banks):

    banks.loc[0, "bank_type"] = "ISSUER"

    with pytest.raises(ValueError, match="Invalid acquiring bank type"):
        validate_merchant_relationships(merchants, banks)


# Test 7: Duplicate parent bank
def test_duplicate_parent_bank(merchants, banks):

    banks = pd.concat([banks, banks.iloc[[0]]], ignore_index=True)

    with pytest.raises(pd.errors.MergeError):
        validate_merchant_relationships(merchants, banks)


# Test 8: Many merchants referencing one bank
def test_many_to_one_relationship(merchants, banks):

    second_merchant = merchants.copy()

    second_merchant.loc[0, "merchant_id"] = "MER000002"

    merchants = pd.concat([merchants, second_merchant], ignore_index=True)

    result = validate_merchant_relationships(merchants, banks)

    assert len(result) == 2
