import pandas as pd
import pytest

from src.validation.refund_relationships import (
    validate_refund_relationships,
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
                "customer_id": "CUST000001",
                "merchant_id": "MER000001",
                "transaction_currency": "USD",
                "transaction_amount_minor": 10000,
            }
        ]
    )

    authorizations = pd.DataFrame(
        [
            {
                "transaction_id": "TXN0000000001",
                "authorization_status": "APPROVED",
            }
        ]
    )

    settlements = pd.DataFrame(
        [
            {
                "settlement_id": "STL0000000001",
                "transaction_id": "TXN0000000001",
                "settlement_timestamp": pd.Timestamp(
                    "2026-01-17 10:30:00",
                    tz="UTC",
                ),
                "settlement_status": "SETTLED",
            }
        ]
    )

    refunds = pd.DataFrame(
        [
            {
                "refund_id": "REF0000000001",
                "transaction_id": "TXN0000000001",
                "merchant_id": "MER000001",
                "customer_id": "CUST000001",
                "refund_timestamp": pd.Timestamp(
                    "2026-01-20 10:30:00",
                    tz="UTC",
                ),
                "refund_type": "FULL",
                "refund_reason": "PRODUCT_RETURN",
                "refund_currency": "USD",
                "original_amount_minor": 10000,
                "refund_amount_minor": 10000,
                "refund_status": "COMPLETED",
            }
        ]
    )

    return {
        "refunds": refunds,
        "transactions": transactions,
        "authorizations": authorizations,
        "settlements": settlements,
    }


# Test 1: Valid full refund


def test_valid_full_refund(payment_data):

    result = validate_refund_relationships(**payment_data)

    assert len(result) == 1

    assert result["refund_amount_minor"].iloc[0] == 10000


# Test 2: Valid partial refund


def test_valid_partial_refund(payment_data):

    payment_data["refunds"].loc[0, "refund_type"] = "PARTIAL"

    payment_data["refunds"].loc[0, "refund_amount_minor"] = 3000

    result = validate_refund_relationships(**payment_data)

    assert result["refund_amount_minor"].iloc[0] == 3000


# Tests 3-14: Invalid refund scenarios


@pytest.mark.parametrize(
    "dataset,column,value,error_message",
    [
        (
            "refunds",
            "transaction_id",
            "TXN9999999999",
            "Invalid transaction foreign key",
        ),
        (
            "refunds",
            "customer_id",
            "CUST999999",
            "Customer mismatch",
        ),
        (
            "refunds",
            "merchant_id",
            "MER999999",
            "Merchant mismatch",
        ),
        (
            "refunds",
            "refund_currency",
            "EUR",
            "Refund currency mismatch",
        ),
        (
            "refunds",
            "original_amount_minor",
            20000,
            "Original transaction amount mismatch",
        ),
        (
            "authorizations",
            "authorization_status",
            "DECLINED",
            "Refund for non-approved transaction",
        ),
        (
            "refunds",
            "refund_amount_minor",
            12000,
            "Refund exceeds transaction amount",
        ),
        (
            "refunds",
            "refund_amount_minor",
            -500,
            "Invalid refund amount",
        ),
        (
            "refunds",
            "refund_amount_minor",
            0,
            "Invalid refund amount",
        ),
        (
            "refunds",
            "refund_amount_minor",
            8000,
            "Invalid full refund amount",
        ),
        (
            "refunds",
            "refund_type",
            "PARTIAL",
            "Invalid partial refund amount",
        ),
        (
            "refunds",
            "refund_timestamp",
            pd.Timestamp(
                "2026-01-16 10:30:00",
                tz="UTC",
            ),
            "Refund before or at settlement",
        ),
    ],
)
def test_invalid_refund(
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
        validate_refund_relationships(**payment_data)


# Test 15: Missing authorization


def test_missing_authorization(payment_data):

    payment_data["authorizations"] = payment_data["authorizations"].iloc[0:0]

    with pytest.raises(
        ValueError,
        match="Missing authorization",
    ):
        validate_refund_relationships(**payment_data)


# Test 16: Missing settlement


def test_missing_settlement(payment_data):

    payment_data["settlements"] = payment_data["settlements"].iloc[0:0]

    with pytest.raises(
        ValueError,
        match="Refund without settlement",
    ):
        validate_refund_relationships(**payment_data)


# Test 17: Duplicate transaction reference


def test_duplicate_transaction_reference(payment_data):

    transactions = payment_data["transactions"]

    payment_data["transactions"] = pd.concat(
        [transactions, transactions],
        ignore_index=True,
    )

    with pytest.raises(pd.errors.MergeError):
        validate_refund_relationships(**payment_data)


# Test 18: Duplicate authorization reference


def test_duplicate_authorization_reference(payment_data):

    authorizations = payment_data["authorizations"]

    payment_data["authorizations"] = pd.concat(
        [authorizations, authorizations],
        ignore_index=True,
    )

    with pytest.raises(pd.errors.MergeError):
        validate_refund_relationships(**payment_data)


# Helper function for multiple refunds


def create_multiple_refunds(
    payment_data,
    amounts,
    statuses,
):

    original = payment_data["refunds"].iloc[0]

    records = []

    for i, (amount, status) in enumerate(
        zip(amounts, statuses, strict=True),
        start=1,
    ):
        record = original.copy()

        record["refund_id"] = f"REF{i:010d}"

        record["refund_type"] = "PARTIAL"

        record["refund_amount_minor"] = amount

        record["refund_status"] = status

        records.append(record)

    payment_data["refunds"] = pd.DataFrame(records).reset_index(drop=True)


# Test 19: Valid cumulative partial refunds


def test_valid_cumulative_refunds(payment_data):

    create_multiple_refunds(
        payment_data,
        amounts=[3000, 4000],
        statuses=["COMPLETED", "COMPLETED"],
    )

    result = validate_refund_relationships(**payment_data)

    assert result["refund_amount_minor"].sum() == 7000


# Test 20: Cumulative refund exceeds original amount


def test_excessive_cumulative_refunds(payment_data):

    create_multiple_refunds(
        payment_data,
        amounts=[6000, 5000],
        statuses=["COMPLETED", "COMPLETED"],
    )

    with pytest.raises(
        ValueError,
        match="Cumulative refunds exceed original amount",
    ):
        validate_refund_relationships(**payment_data)


# Test 21: Cumulative refunds equal original amount


def test_exact_cumulative_refund_limit(payment_data):

    create_multiple_refunds(
        payment_data,
        amounts=[6000, 4000],
        statuses=["COMPLETED", "COMPLETED"],
    )

    result = validate_refund_relationships(**payment_data)

    assert result["refund_amount_minor"].sum() == 10000


# Test 22: Pending refund excluded from completed total


def test_pending_refund_excluded(payment_data):

    create_multiple_refunds(
        payment_data,
        amounts=[8000, 5000],
        statuses=["COMPLETED", "PENDING"],
    )

    result = validate_refund_relationships(**payment_data)

    completed = result[result["refund_status"].eq("COMPLETED")]

    assert completed["refund_amount_minor"].sum() == 8000


# Test 23: Failed refund excluded from completed total


def test_failed_refund_excluded(payment_data):

    create_multiple_refunds(
        payment_data,
        amounts=[8000, 5000],
        statuses=["COMPLETED", "FAILED"],
    )

    result = validate_refund_relationships(**payment_data)

    completed = result[result["refund_status"].eq("COMPLETED")]

    assert completed["refund_amount_minor"].sum() == 8000


# Test 24: Duplicate settlements must not multiply refunds


def test_duplicate_settlement_no_join_explosion(
    payment_data,
):

    settlements = payment_data["settlements"]

    duplicate = settlements.copy()

    duplicate.loc[0, "settlement_id"] = "STL0000000002"

    payment_data["settlements"] = pd.concat(
        [settlements, duplicate],
        ignore_index=True,
    )

    result = validate_refund_relationships(**payment_data)

    assert len(result) == 1

    assert result["refund_amount_minor"].sum() == 10000
