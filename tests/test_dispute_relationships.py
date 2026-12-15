import pandas as pd
import pytest

from src.validation.dispute_relationships import (
    validate_dispute_relationships,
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
                "issuing_bank_id": "BANK0001",
                "acquiring_bank_id": "BANK0002",
                "card_network": "VISA",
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
                "refund_timestamp": pd.Timestamp(
                    "2026-01-20 10:30:00",
                    tz="UTC",
                ),
                "refund_amount_minor": 3000,
                "refund_status": "COMPLETED",
            }
        ]
    )

    disputes = pd.DataFrame(
        [
            {
                "dispute_id": "DSP0000000001",
                "transaction_id": "TXN0000000001",
                "customer_id": "CUST000001",
                "merchant_id": "MER000001",
                "issuing_bank_id": "BANK0001",
                "acquiring_bank_id": "BANK0002",
                "card_network": "VISA",
                "dispute_timestamp": pd.Timestamp(
                    "2026-02-01 10:30:00",
                    tz="UTC",
                ),
                "resolution_timestamp": pd.Timestamp(
                    "2026-02-15 10:30:00",
                    tz="UTC",
                ),
                "dispute_reason": "PRODUCT_NOT_RECEIVED",
                "dispute_status": "CUSTOMER_WON",
                "dispute_currency": "USD",
                "original_amount_minor": 10000,
                "previously_refunded_minor": 3000,
                "dispute_amount_minor": 5000,
                "chargeback_amount_minor": 5000,
            }
        ]
    )

    return {
        "disputes": disputes,
        "transactions": transactions,
        "authorizations": authorizations,
        "settlements": settlements,
        "refunds": refunds,
    }


# Test 1: Valid customer-won dispute


def test_valid_customer_won(payment_data):

    result = validate_dispute_relationships(**payment_data)

    assert len(result) == 1

    assert result["total_final_reversal_minor"].iloc[0] == 8000


# Test 2: Valid merchant-won dispute


def test_valid_merchant_won(payment_data):

    disputes = payment_data["disputes"]

    disputes.loc[0, "dispute_status"] = "MERCHANT_WON"

    disputes.loc[0, "chargeback_amount_minor"] = 0

    result = validate_dispute_relationships(**payment_data)

    assert result["total_final_reversal_minor"].iloc[0] == 3000


# Tests 3-4: Valid unresolved disputes


@pytest.mark.parametrize(
    "status",
    ["OPEN", "UNDER_REVIEW"],
)
def test_valid_unresolved_dispute(
    payment_data,
    status,
):

    disputes = payment_data["disputes"]

    disputes.loc[0, "dispute_status"] = status

    disputes.loc[0, "chargeback_amount_minor"] = 0

    disputes.loc[0, "resolution_timestamp"] = pd.NaT

    result = validate_dispute_relationships(**payment_data)

    assert len(result) == 1

    assert result["resolution_timestamp"].isna().all()


# Tests 5-21: Invalid dispute scenarios


@pytest.mark.parametrize(
    "dataset,column,value,error_message",
    [
        (
            "disputes",
            "transaction_id",
            "TXN9999999999",
            "Invalid transaction foreign key",
        ),
        (
            "disputes",
            "customer_id",
            "CUST999999",
            "customer_id mismatch",
        ),
        (
            "disputes",
            "merchant_id",
            "MER999999",
            "merchant_id mismatch",
        ),
        (
            "disputes",
            "issuing_bank_id",
            "BANK9999",
            "issuing_bank_id mismatch",
        ),
        (
            "disputes",
            "acquiring_bank_id",
            "BANK9999",
            "acquiring_bank_id mismatch",
        ),
        (
            "disputes",
            "card_network",
            "MASTERCARD",
            "card_network mismatch",
        ),
        (
            "disputes",
            "dispute_currency",
            "EUR",
            "dispute_currency mismatch",
        ),
        (
            "disputes",
            "original_amount_minor",
            20000,
            "original_amount_minor mismatch",
        ),
        (
            "authorizations",
            "authorization_status",
            "DECLINED",
            "Dispute for non-approved transaction",
        ),
        (
            "disputes",
            "previously_refunded_minor",
            2000,
            "Previously refunded amount mismatch",
        ),
        (
            "disputes",
            "dispute_amount_minor",
            8000,
            "Dispute exceeds remaining balance",
        ),
        (
            "disputes",
            "dispute_amount_minor",
            0,
            "Invalid dispute amount",
        ),
        (
            "disputes",
            "chargeback_amount_minor",
            6000,
            "Invalid chargeback amount",
        ),
        (
            "disputes",
            "dispute_timestamp",
            pd.Timestamp(
                "2026-01-16 10:30:00",
                tz="UTC",
            ),
            "Dispute before or at settlement",
        ),
        (
            "disputes",
            "dispute_timestamp",
            pd.Timestamp(
                "2026-01-19 10:30:00",
                tz="UTC",
            ),
            "Dispute before or at completed refund",
        ),
        (
            "disputes",
            "resolution_timestamp",
            pd.NaT,
            "Invalid resolution timestamp presence",
        ),
        (
            "disputes",
            "resolution_timestamp",
            pd.Timestamp(
                "2026-01-31 10:30:00",
                tz="UTC",
            ),
            "Resolution before or at dispute",
        ),
    ],
)
def test_invalid_dispute(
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
        validate_dispute_relationships(**payment_data)


# Test 22: Missing authorization


def test_missing_authorization(payment_data):

    payment_data["authorizations"] = payment_data["authorizations"].iloc[0:0]

    with pytest.raises(
        ValueError,
        match="Missing authorization",
    ):
        validate_dispute_relationships(**payment_data)


# Test 23: Missing settlement


def test_missing_settlement(payment_data):

    payment_data["settlements"] = payment_data["settlements"].iloc[0:0]

    with pytest.raises(
        ValueError,
        match="Dispute without settlement",
    ):
        validate_dispute_relationships(**payment_data)


# Test 24: Fully refunded transaction


def test_fully_refunded_transaction(payment_data):

    payment_data["refunds"].loc[0, "refund_amount_minor"] = 10000

    payment_data["disputes"].loc[0, "previously_refunded_minor"] = 10000

    with pytest.raises(
        ValueError,
        match="No remaining disputable balance",
    ):
        validate_dispute_relationships(**payment_data)


# Test 25: Exact financial reversal limit


def test_exact_reversal_limit(payment_data):

    disputes = payment_data["disputes"]

    disputes.loc[0, "dispute_amount_minor"] = 7000

    disputes.loc[0, "chargeback_amount_minor"] = 7000

    result = validate_dispute_relationships(**payment_data)

    assert result["total_final_reversal_minor"].iloc[0] == 10000


# Test 26: Pending refund excluded


def test_pending_refund_excluded(payment_data):

    payment_data["refunds"].loc[0, "refund_status"] = "PENDING"

    payment_data["disputes"].loc[0, "previously_refunded_minor"] = 0

    result = validate_dispute_relationships(**payment_data)

    assert result["actual_refunded_minor"].iloc[0] == 0


# Test 27: Failed refund excluded


def test_failed_refund_excluded(payment_data):

    payment_data["refunds"].loc[0, "refund_status"] = "FAILED"

    payment_data["disputes"].loc[0, "previously_refunded_minor"] = 0

    result = validate_dispute_relationships(**payment_data)

    assert result["actual_refunded_minor"].iloc[0] == 0


# Test 28: Duplicate transaction reference


def test_duplicate_transaction_reference(payment_data):

    transactions = payment_data["transactions"]

    payment_data["transactions"] = pd.concat(
        [transactions, transactions],
        ignore_index=True,
    )

    with pytest.raises(pd.errors.MergeError):
        validate_dispute_relationships(**payment_data)


# Test 29: Multiple disputes for same transaction


def test_duplicate_dispute_transaction(payment_data):

    disputes = payment_data["disputes"]

    duplicate = disputes.copy()

    duplicate.loc[0, "dispute_id"] = "DSP0000000002"

    payment_data["disputes"] = pd.concat(
        [disputes, duplicate],
        ignore_index=True,
    )

    with pytest.raises(pd.errors.MergeError):
        validate_dispute_relationships(**payment_data)


# Test 30: Duplicate settlements must not multiply disputes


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

    result = validate_dispute_relationships(**payment_data)

    assert len(result) == 1

    assert result["chargeback_amount_minor"].sum() == 5000
