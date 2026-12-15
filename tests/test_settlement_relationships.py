import pandas as pd
import pytest

from src.validation.settlement_relationships import (
    validate_settlement_relationships,
)


@pytest.fixture
def payment_data():

    transactions = pd.DataFrame(
        [
            {
                "transaction_id": "TXN0000000001",
                "transaction_timestamp": pd.Timestamp(
                    "2026-01-15 10:30:00",
                    tz="UTC",
                ),
                "merchant_id": "MER000001",
                "acquiring_bank_id": "BANK0002",
                "transaction_currency": "USD",
                "transaction_amount_minor": 10000,
                "transaction_type": "CROSS_BORDER",
            }
        ]
    )

    authorizations = pd.DataFrame(
        [
            {
                "authorization_id": "AUTH0000000001",
                "transaction_id": "TXN0000000001",
                "authorization_timestamp": pd.Timestamp(
                    "2026-01-15 10:30:00.500",
                    tz="UTC",
                ),
                "authorization_status": "APPROVED",
            }
        ]
    )

    settlements = pd.DataFrame(
        [
            {
                "settlement_id": "STL0000000001",
                "transaction_id": "TXN0000000001",
                "authorization_id": "AUTH0000000001",
                "settlement_timestamp": pd.Timestamp(
                    "2026-01-17 10:30:00.500",
                    tz="UTC",
                ),
                "acquiring_bank_id": "BANK0002",
                "merchant_id": "MER000001",
                "settlement_currency": "USD",
                "gross_amount_minor": 10000,
                "processing_fee_minor": 250,
                "net_settlement_amount_minor": 9750,
                "settlement_status": "SETTLED",
            }
        ]
    )

    return {
        "settlements": settlements,
        "transactions": transactions,
        "authorizations": authorizations,
    }


# Test 1: Valid settlement


def test_valid_settlement(payment_data):

    result = validate_settlement_relationships(**payment_data)

    assert len(result) == 1

    assert result["net_settlement_amount_minor"].iloc[0] == 9750


# Tests 2-10: Invalid relationship scenarios


@pytest.mark.parametrize(
    "dataset,column,value,error_message",
    [
        (
            "settlements",
            "transaction_id",
            "TXN9999999999",
            "Invalid transaction foreign key",
        ),
        (
            "settlements",
            "authorization_id",
            "AUTH9999999999",
            "Invalid authorization foreign key",
        ),
        (
            "settlements",
            "merchant_id",
            "MER999999",
            "Merchant mismatch",
        ),
        (
            "settlements",
            "acquiring_bank_id",
            "BANK9999",
            "Acquiring bank mismatch",
        ),
        (
            "settlements",
            "settlement_currency",
            "EUR",
            "Settlement currency mismatch",
        ),
        (
            "settlements",
            "gross_amount_minor",
            12000,
            "Gross amount mismatch",
        ),
        (
            "authorizations",
            "transaction_id",
            "TXN9999999999",
            "Authorization transaction mismatch",
        ),
        (
            "authorizations",
            "authorization_status",
            "DECLINED",
            "Settlement for non-approved transaction",
        ),
        (
            "settlements",
            "settlement_timestamp",
            pd.Timestamp(
                "2026-01-15 10:29:00",
                tz="UTC",
            ),
            "Settlement before authorization",
        ),
    ],
)
def test_invalid_settlement(
    payment_data,
    dataset,
    column,
    value,
    error_message,
):

    payment_data[dataset].loc[0, column] = value

    with pytest.raises(
        ValueError,
        match=error_message,
    ):
        validate_settlement_relationships(**payment_data)


# Test 11: Duplicate transaction reference


def test_duplicate_transaction_reference(payment_data):

    transactions = payment_data["transactions"]

    payment_data["transactions"] = pd.concat(
        [transactions, transactions],
        ignore_index=True,
    )

    with pytest.raises(pd.errors.MergeError):
        validate_settlement_relationships(**payment_data)


# Test 12: Duplicate authorization reference


def test_duplicate_authorization_reference(payment_data):

    authorizations = payment_data["authorizations"]

    payment_data["authorizations"] = pd.concat(
        [authorizations, authorizations],
        ignore_index=True,
    )

    with pytest.raises(pd.errors.MergeError):
        validate_settlement_relationships(**payment_data)


# Test 13: Under-settlement must be retained


def test_under_settlement_retained(payment_data):

    payment_data["settlements"].loc[0, "net_settlement_amount_minor"] = 9500

    result = validate_settlement_relationships(**payment_data)

    assert len(result) == 1

    assert result["net_settlement_amount_minor"].iloc[0] == 9500


# Test 14: Over-settlement must be retained


def test_over_settlement_retained(payment_data):

    payment_data["settlements"].loc[0, "net_settlement_amount_minor"] = 9900

    result = validate_settlement_relationships(**payment_data)

    assert len(result) == 1

    assert result["net_settlement_amount_minor"].iloc[0] == 9900


# Test 15: Duplicate payment must be retained


def test_duplicate_settlement_retained(payment_data):

    settlements = payment_data["settlements"]

    duplicate = settlements.copy()

    duplicate.loc[0, "settlement_id"] = "STL0000000002"

    payment_data["settlements"] = pd.concat(
        [settlements, duplicate],
        ignore_index=True,
    )

    result = validate_settlement_relationships(**payment_data)

    assert len(result) == 2

    assert result["settlement_id"].is_unique

    assert result["transaction_id"].nunique() == 1


# Test 16: Missing settlement must be allowed


def test_missing_settlement_retained(payment_data):

    payment_data["settlements"] = payment_data["settlements"].iloc[0:0]

    result = validate_settlement_relationships(**payment_data)

    assert result.empty


# Test 17: Delayed settlement must be retained


def test_delayed_settlement_retained(payment_data):

    payment_data["settlements"].loc[0, "settlement_timestamp"] = pd.Timestamp(
        "2026-01-22 10:30:00.500",
        tz="UTC",
    )

    result = validate_settlement_relationships(**payment_data)

    assert len(result) == 1

    delay = (
        result["settlement_timestamp"].iloc[0]
        - result["authorization_timestamp"].iloc[0]
    )

    assert delay.days == 7


# Test 18: Zero net settlement must be retained


def test_zero_net_settlement_retained(payment_data):

    payment_data["settlements"].loc[0, "net_settlement_amount_minor"] = 0

    result = validate_settlement_relationships(**payment_data)

    assert result["net_settlement_amount_minor"].iloc[0] == 0


# Test 19: Settlement before transaction


def test_settlement_before_transaction(payment_data):

    payment_data["transactions"].loc[0, "transaction_timestamp"] = pd.Timestamp(
        "2026-01-18 10:30:00",
        tz="UTC",
    )

    with pytest.raises(
        ValueError,
        match="Settlement before transaction",
    ):
        validate_settlement_relationships(**payment_data)


# Test 20: Multiple independent settlements


def test_multiple_independent_settlements(payment_data):

    transaction = payment_data["transactions"].copy()
    authorization = payment_data["authorizations"].copy()
    settlement = payment_data["settlements"].copy()

    transaction.loc[0, "transaction_id"] = "TXN0000000002"

    authorization.loc[0, "transaction_id"] = "TXN0000000002"

    authorization.loc[0, "authorization_id"] = "AUTH0000000002"

    settlement.loc[0, "transaction_id"] = "TXN0000000002"

    settlement.loc[0, "authorization_id"] = "AUTH0000000002"

    settlement.loc[0, "settlement_id"] = "STL0000000002"

    for dataset, record in [
        ("transactions", transaction),
        ("authorizations", authorization),
        ("settlements", settlement),
    ]:
        payment_data[dataset] = pd.concat(
            [payment_data[dataset], record],
            ignore_index=True,
        )

    result = validate_settlement_relationships(**payment_data)

    assert len(result) == 2

    assert result["transaction_id"].nunique() == 2

    assert result["settlement_id"].is_unique
