import pandas as pd
import pytest

from src.validation.card_relationships import validate_card_relationships


@pytest.fixture
def customers():

    return pd.DataFrame(
        {
            "customer_id": ["CUST000001"],
            "country": ["India"],
            "currency": ["INR"],
            "customer_status": ["ACTIVE"],
            "registration_date": ["2023-01-01"],
        }
    )


@pytest.fixture
def banks():

    return pd.DataFrame(
        {
            "bank_id": ["BANK0001"],
            "country": ["India"],
            "currency": ["INR"],
            "bank_status": ["ACTIVE"],
            "bank_type": ["BOTH"],
        }
    )


@pytest.fixture
def cards():

    return pd.DataFrame(
        {
            "card_id": ["CARD000001"],
            "customer_id": ["CUST000001"],
            "issuing_bank_id": ["BANK0001"],
            "card_type": ["DEBIT"],
            "card_network": ["VISA"],
            "card_currency": ["INR"],
            "card_status": ["ACTIVE"],
            "issued_date": pd.to_datetime(["2024-01-01"]),
            "expiry_date": pd.to_datetime(["2027-01-01"]),
        }
    )


# Test 1: Valid card
def test_valid_card(cards, customers, banks):

    result = validate_card_relationships(cards, customers, banks)

    assert len(result) == 1


# Test 2: Invalid customer foreign key
def test_invalid_customer(cards, customers, banks):

    cards.loc[0, "customer_id"] = "CUST999999"

    with pytest.raises(ValueError, match="Invalid customer foreign key"):
        validate_card_relationships(cards, customers, banks)


# Test 3: Invalid bank foreign key
def test_invalid_bank(cards, customers, banks):

    cards.loc[0, "issuing_bank_id"] = "BANK9999"

    with pytest.raises(ValueError, match="Invalid bank foreign key"):
        validate_card_relationships(cards, customers, banks)


# Test 4: Inactive customer
def test_inactive_customer(cards, customers, banks):

    customers.loc[0, "customer_status"] = "INACTIVE"

    with pytest.raises(ValueError, match="Inactive customer found"):
        validate_card_relationships(cards, customers, banks)


# Test 5: Inactive issuing bank
def test_inactive_bank(cards, customers, banks):

    banks.loc[0, "bank_status"] = "INACTIVE"

    with pytest.raises(ValueError, match="Inactive issuing bank"):
        validate_card_relationships(cards, customers, banks)


# Test 6: Invalid issuing bank type
def test_invalid_bank_type(cards, customers, banks):

    banks.loc[0, "bank_type"] = "ACQUIRER"

    with pytest.raises(ValueError, match="Invalid issuing bank type"):
        validate_card_relationships(cards, customers, banks)


# Test 7: Country mismatch
def test_country_mismatch(cards, customers, banks):

    banks.loc[0, "country"] = "USA"

    with pytest.raises(ValueError, match="Country mismatch"):
        validate_card_relationships(cards, customers, banks)


# Test 8: Customer currency mismatch
def test_customer_currency(cards, customers, banks):

    cards.loc[0, "card_currency"] = "USD"

    with pytest.raises(ValueError, match="Customer currency mismatch"):
        validate_card_relationships(cards, customers, banks)


# Test 9: Bank currency mismatch
def test_bank_currency(cards, customers, banks):

    banks.loc[0, "currency"] = "USD"

    with pytest.raises(ValueError, match="Bank currency mismatch"):
        validate_card_relationships(cards, customers, banks)


# Test 10: Card issued before registration
def test_invalid_issued_date(cards, customers, banks):

    cards.loc[0, "issued_date"] = pd.Timestamp("2022-01-01")

    with pytest.raises(ValueError, match="Card issued before registration"):
        validate_card_relationships(cards, customers, banks)


# Test 11: Expiry status mismatch
def test_expiry_status(cards, customers, banks):

    cards.loc[0, "expiry_date"] = pd.Timestamp("2025-01-01")

    with pytest.raises(ValueError, match="Card expiry status mismatch"):
        validate_card_relationships(cards, customers, banks)


# Test 12: Duplicate parent customer
def test_duplicate_customer(cards, customers, banks):

    customers = pd.concat([customers, customers], ignore_index=True)

    with pytest.raises(pd.errors.MergeError):
        validate_card_relationships(cards, customers, banks)


# Test 13: Duplicate parent bank
def test_duplicate_bank(cards, customers, banks):

    banks = pd.concat([banks, banks], ignore_index=True)

    with pytest.raises(pd.errors.MergeError):
        validate_card_relationships(cards, customers, banks)


# Test 14: Multiple cards per customer
def test_multiple_cards(cards, customers, banks):

    second_card = cards.copy()

    second_card.loc[0, "card_id"] = "CARD000002"

    cards = pd.concat([cards, second_card], ignore_index=True)

    result = validate_card_relationships(cards, customers, banks)

    assert len(result) == 2
