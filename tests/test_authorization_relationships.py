import pandas as pd
import pytest

from src.validation.authorization_relationships import (
    validate_authorization_relationships,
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
                "issuing_bank_id": "BANK0001",
                "card_network": "VISA",
                "billing_amount_minor": 850000,
                "billing_currency": "INR",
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
                "issuing_bank_id": "BANK0001",
                "card_network": "VISA",
                "authorization_status": "APPROVED",
                "response_code": "00",
                "response_reason": "APPROVED",
                "requested_amount_minor": 850000,
                "authorized_amount_minor": 850000,
                "authorization_currency": "INR",
                "authorization_code": "A0000000001",
                "response_latency_ms": 500,
            }
        ]
    )

    return {
        "authorizations": authorizations,
        "transactions": transactions,
        "min_latency_ms": 50,
        "max_latency_ms": 2000,
    }


# Test 1: Valid approved authorization


def test_valid_approved_authorization(payment_data):

    result = validate_authorization_relationships(**payment_data)

    assert len(result) == 1

    assert result["authorization_status"].iloc[0] == "APPROVED"


# Test 2: Valid declined authorization


def test_valid_declined_authorization(payment_data):

    auth = payment_data["authorizations"]

    auth.loc[0, "authorization_status"] = "DECLINED"
    auth.loc[0, "response_code"] = "51"
    auth.loc[0, "response_reason"] = "INSUFFICIENT_FUNDS"
    auth.loc[0, "authorized_amount_minor"] = 0
    auth.loc[0, "authorization_code"] = None

    result = validate_authorization_relationships(**payment_data)

    assert len(result) == 1

    assert result["authorized_amount_minor"].iloc[0] == 0


# Tests 3-14: Invalid authorization scenarios


@pytest.mark.parametrize(
    "column,value,error_message",
    [
        (
            "response_code",
            "51",
            "Response code and status mismatch",
        ),
        (
            "response_reason",
            "SUSPECTED_FRAUD",
            "Response reason mismatch",
        ),
        (
            "authorized_amount_minor",
            800000,
            "Authorized amount mismatch",
        ),
        (
            "authorization_code",
            None,
            "Authorization code presence mismatch",
        ),
        (
            "transaction_id",
            "TXN9999999999",
            "Missing transaction or authorization",
        ),
        (
            "issuing_bank_id",
            "BANK9999",
            "Issuing bank mismatch",
        ),
        (
            "card_network",
            "MASTERCARD",
            "Card network mismatch",
        ),
        (
            "authorization_currency",
            "USD",
            "Authorization currency mismatch",
        ),
        (
            "response_latency_ms",
            20,
            "Latency outside configured range",
        ),
        (
            "response_latency_ms",
            3000,
            "Latency outside configured range",
        ),
        (
            "response_latency_ms",
            600,
            "Authorization timestamp mismatch",
        ),
        (
            "authorization_timestamp",
            pd.Timestamp(
                "2026-01-15 10:29:59",
                tz="UTC",
            ),
            "Authorization timestamp mismatch",
        ),
    ],
)
def test_invalid_authorization(
    payment_data,
    column,
    value,
    error_message,
):

    payment_data["authorizations"].loc[0, column] = value

    with pytest.raises(
        ValueError,
        match=error_message,
    ):
        validate_authorization_relationships(**payment_data)


# Test 15: Incorrect requested amount


def test_requested_amount_mismatch(payment_data):

    auth = payment_data["authorizations"]

    auth.loc[0, "requested_amount_minor"] = 900000
    auth.loc[0, "authorized_amount_minor"] = 900000

    with pytest.raises(
        ValueError,
        match="Requested amount mismatch",
    ):
        validate_authorization_relationships(**payment_data)


# Test 16: Missing authorization


def test_missing_authorization(payment_data):

    payment_data["authorizations"] = payment_data["authorizations"].iloc[0:0]

    with pytest.raises(
        ValueError,
        match="Missing transaction or authorization",
    ):
        validate_authorization_relationships(**payment_data)


# Test 17: Duplicate transaction reference


def test_duplicate_transaction(payment_data):

    transactions = payment_data["transactions"]

    payment_data["transactions"] = pd.concat(
        [transactions, transactions],
        ignore_index=True,
    )

    with pytest.raises(pd.errors.MergeError):
        validate_authorization_relationships(**payment_data)


# Test 18: Duplicate authorization code


def test_duplicate_authorization_code(payment_data):

    auth = payment_data["authorizations"]

    payment_data["authorizations"] = pd.concat(
        [auth, auth],
        ignore_index=True,
    )

    with pytest.raises(
        ValueError,
        match="Duplicate authorization codes",
    ):
        validate_authorization_relationships(**payment_data)


# Test 19: Declined payment with nonzero amount


def test_declined_payment_with_amount(payment_data):

    auth = payment_data["authorizations"]

    auth.loc[0, "authorization_status"] = "DECLINED"
    auth.loc[0, "response_code"] = "51"
    auth.loc[0, "response_reason"] = "INSUFFICIENT_FUNDS"
    auth.loc[0, "authorization_code"] = None

    with pytest.raises(
        ValueError,
        match="Authorized amount mismatch",
    ):
        validate_authorization_relationships(**payment_data)


# Test 20: Declined payment with authorization code


def test_declined_payment_with_code(payment_data):

    auth = payment_data["authorizations"]

    auth.loc[0, "authorization_status"] = "DECLINED"
    auth.loc[0, "response_code"] = "51"
    auth.loc[0, "response_reason"] = "INSUFFICIENT_FUNDS"
    auth.loc[0, "authorized_amount_minor"] = 0

    with pytest.raises(
        ValueError,
        match="Authorization code presence mismatch",
    ):
        validate_authorization_relationships(**payment_data)
