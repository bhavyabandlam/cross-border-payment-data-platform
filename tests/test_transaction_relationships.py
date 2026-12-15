from decimal import Decimal

import pandas as pd
import pytest

from src.validation.transaction_relationships import (
    validate_transaction_relationships,
)


@pytest.fixture
def payment_data():

    customers = pd.DataFrame(
        [
            {
                "customer_id": "CUST000001",
                "country": "India",
                "currency": "INR",
                "customer_status": "ACTIVE",
                "registration_date": "2023-01-01",
            }
        ]
    )

    cards = pd.DataFrame(
        [
            {
                "card_id": "CARD000001",
                "customer_id": "CUST000001",
                "issuing_bank_id": "BANK0001",
                "card_currency": "INR",
                "card_network": "VISA",
                "card_status": "ACTIVE",
                "issued_date": "2024-01-01",
                "expiry_date": "2027-01-01",
            }
        ]
    )

    merchants = pd.DataFrame(
        [
            {
                "merchant_id": "MER000001",
                "country": "USA",
                "currency": "USD",
                "acquiring_bank_id": "BANK0002",
                "merchant_status": "ACTIVE",
                "onboarding_date": "2023-01-01",
            }
        ]
    )

    banks = pd.DataFrame(
        [
            {
                "bank_id": "BANK0001",
                "country": "India",
                "currency": "INR",
                "bank_status": "ACTIVE",
                "bank_type": "BOTH",
            },
            {
                "bank_id": "BANK0002",
                "country": "USA",
                "currency": "USD",
                "bank_status": "ACTIVE",
                "bank_type": "BOTH",
            },
        ]
    )

    fx_rates = pd.DataFrame(
        [
            {
                "fx_rate_id": "FX00000001",
                "rate_date": "2026-01-15",
                "base_currency": "USD",
                "quote_currency": "INR",
                "exchange_rate": "85.00",
            }
        ]
    )

    transactions = pd.DataFrame(
        [
            {
                "transaction_id": "TXN0000000001",
                "transaction_timestamp": pd.Timestamp(
                    "2026-01-15 10:30:00",
                    tz="UTC",
                ),
                "customer_id": "CUST000001",
                "card_id": "CARD000001",
                "merchant_id": "MER000001",
                "issuing_bank_id": "BANK0001",
                "acquiring_bank_id": "BANK0002",
                "customer_country": "India",
                "merchant_country": "USA",
                "card_network": "VISA",
                "transaction_type": "CROSS_BORDER",
                "transaction_currency": "USD",
                "billing_currency": "INR",
                "transaction_amount_minor": 10000,
                "billing_amount_minor": 850000,
                "fx_rate_id": "FX00000001",
                "exchange_rate": Decimal("85.00"),
                "payment_channel": "ONLINE",
            }
        ]
    )

    return {
        "transactions": transactions,
        "customers": customers,
        "cards": cards,
        "merchants": merchants,
        "banks": banks,
        "fx_rates": fx_rates,
    }


# Test 1: Valid transaction


def test_valid_transaction(payment_data):

    result = validate_transaction_relationships(**payment_data)

    assert len(result) == 1

    assert result["billing_difference_minor"].iloc[0] == 0


# Tests 2-18 and 20: Invalid transaction scenarios


@pytest.mark.parametrize(
    "dataset,column,value,error_message",
    [
        (
            "transactions",
            "customer_id",
            "CUST999999",
            "Invalid customer foreign key",
        ),
        (
            "transactions",
            "card_id",
            "CARD999999",
            "Invalid card foreign key",
        ),
        (
            "transactions",
            "merchant_id",
            "MER999999",
            "Invalid merchant foreign key",
        ),
        (
            "cards",
            "customer_id",
            "CUST999999",
            "Card ownership mismatch",
        ),
        (
            "customers",
            "customer_status",
            "INACTIVE",
            "Inactive customer",
        ),
        (
            "cards",
            "card_status",
            "BLOCKED",
            "Inactive card",
        ),
        (
            "merchants",
            "merchant_status",
            "INACTIVE",
            "Inactive merchant",
        ),
        (
            "transactions",
            "issuing_bank_id",
            "BANK9999",
            "Issuing bank mismatch",
        ),
        (
            "transactions",
            "acquiring_bank_id",
            "BANK9999",
            "Acquiring bank mismatch",
        ),
        (
            "transactions",
            "billing_currency",
            "EUR",
            "Billing currency mismatch",
        ),
        (
            "cards",
            "issued_date",
            "2026-02-01",
            "Transaction before card issuance",
        ),
        (
            "cards",
            "expiry_date",
            "2026-01-01",
            "Transaction using expired card",
        ),
        (
            "transactions",
            "fx_rate_id",
            "FX99999999",
            "Invalid FX foreign key",
        ),
        (
            "transactions",
            "exchange_rate",
            Decimal("90.00"),
            "FX exchange rate mismatch",
        ),
        (
            "transactions",
            "billing_amount_minor",
            800000,
            "Financial billing amount mismatch",
        ),
        (
            "fx_rates",
            "rate_date",
            "2026-01-14",
            "FX rate date mismatch",
        ),
        (
            "transactions",
            "card_network",
            "MASTERCARD",
            "Card network mismatch",
        ),
    ],
)
def test_invalid_transaction(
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
        validate_transaction_relationships(**payment_data)


# Test: Duplicate parent customer


def test_duplicate_reference_customer(payment_data):

    customers = payment_data["customers"]

    payment_data["customers"] = pd.concat(
        [customers, customers],
        ignore_index=True,
    )

    with pytest.raises(pd.errors.MergeError):
        validate_transaction_relationships(**payment_data)


# Test: Multiple transactions per customer


def test_multiple_transactions(payment_data):

    second_transaction = payment_data["transactions"].copy()

    second_transaction.loc[0, "transaction_id"] = "TXN0000000002"

    payment_data["transactions"] = pd.concat(
        [
            payment_data["transactions"],
            second_transaction,
        ],
        ignore_index=True,
    )

    result = validate_transaction_relationships(**payment_data)

    assert len(result) == 2

    assert result["billing_difference_minor"].eq(0).all()
