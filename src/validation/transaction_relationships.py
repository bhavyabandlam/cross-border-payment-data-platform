from decimal import Decimal

import pandas as pd

from src.common.money import convert_currency


def require(condition, message):
    if not condition.fillna(False).all():
        failed_rows = int((~condition.fillna(False)).sum())
        raise ValueError(f"{message}: {failed_rows} records")


def validate_transaction_relationships(
    transactions: pd.DataFrame,
    customers: pd.DataFrame,
    cards: pd.DataFrame,
    merchants: pd.DataFrame,
    banks: pd.DataFrame,
    fx_rates: pd.DataFrame,
) -> pd.DataFrame:

    # 1. Prepare customer reference data

    customer_ref = customers[
        [
            "customer_id",
            "country",
            "currency",
            "customer_status",
            "registration_date",
        ]
    ].rename(
        columns={
            "country": "ref_customer_country",
            "currency": "ref_customer_currency",
        }
    )

    merged = transactions.merge(
        customer_ref,
        on="customer_id",
        how="left",
        validate="many_to_one",
        indicator="customer_match",
    )

    require(
        merged["customer_match"].eq("both"),
        "Invalid customer foreign key",
    )

    require(
        merged["customer_status"].eq("ACTIVE"),
        "Inactive customer",
    )

    require(
        merged["customer_country"].eq(merged["ref_customer_country"]),
        "Customer country mismatch",
    )

    print("Customer relationship checks passed!")

    # 2. Validate card relationships

    card_ref = cards[
        [
            "card_id",
            "customer_id",
            "issuing_bank_id",
            "card_currency",
            "card_network",
            "card_status",
            "issued_date",
            "expiry_date",
        ]
    ].rename(
        columns={
            "customer_id": "ref_card_customer_id",
            "issuing_bank_id": "ref_issuing_bank_id",
            "card_network": "ref_card_network",
        }
    )

    merged = merged.merge(
        card_ref,
        on="card_id",
        how="left",
        validate="many_to_one",
        indicator="card_match",
    )

    require(
        merged["card_match"].eq("both"),
        "Invalid card foreign key",
    )

    require(
        merged["customer_id"].eq(merged["ref_card_customer_id"]),
        "Card ownership mismatch",
    )

    require(
        merged["card_status"].eq("ACTIVE"),
        "Inactive card",
    )

    require(
        merged["issuing_bank_id"].eq(merged["ref_issuing_bank_id"]),
        "Issuing bank mismatch",
    )

    require(
        merged["card_network"].eq(merged["ref_card_network"]),
        "Card network mismatch",
    )

    require(
        merged["billing_currency"].eq(merged["card_currency"]),
        "Billing currency mismatch",
    )

    require(
        merged["billing_currency"].eq(merged["ref_customer_currency"]),
        "Customer currency mismatch",
    )

    print("Card relationship checks passed!")

    # 3. Validate merchant relationships

    merchant_ref = merchants[
        [
            "merchant_id",
            "country",
            "currency",
            "acquiring_bank_id",
            "merchant_status",
            "onboarding_date",
        ]
    ].rename(
        columns={
            "country": "ref_merchant_country",
            "currency": "ref_merchant_currency",
            "acquiring_bank_id": "ref_acquiring_bank_id",
        }
    )

    merged = merged.merge(
        merchant_ref,
        on="merchant_id",
        how="left",
        validate="many_to_one",
        indicator="merchant_match",
    )

    require(
        merged["merchant_match"].eq("both"),
        "Invalid merchant foreign key",
    )

    require(
        merged["merchant_status"].eq("ACTIVE"),
        "Inactive merchant",
    )

    require(
        merged["merchant_country"].eq(merged["ref_merchant_country"]),
        "Merchant country mismatch",
    )

    require(
        merged["transaction_currency"].eq(merged["ref_merchant_currency"]),
        "Transaction currency mismatch",
    )

    require(
        merged["acquiring_bank_id"].eq(merged["ref_acquiring_bank_id"]),
        "Acquiring bank mismatch",
    )

    print("Merchant relationship checks passed!")

    # 4. Validate bank relationships

    if banks["bank_id"].isna().any():
        raise ValueError("Missing bank ID")

    bank_lookup = banks.set_index("bank_id")
    if not bank_lookup.index.is_unique:
        raise ValueError("Duplicate bank IDs")

    require(
        merged["issuing_bank_id"].isin(bank_lookup.index),
        "Invalid issuing bank foreign key",
    )

    require(
        merged["acquiring_bank_id"].isin(bank_lookup.index),
        "Invalid acquiring bank foreign key",
    )

    for role, allowed_types, country, currency in [
        (
            "issuing",
            ["ISSUER", "BOTH"],
            "customer_country",
            "billing_currency",
        ),
        (
            "acquiring",
            ["ACQUIRER", "BOTH"],
            "merchant_country",
            "transaction_currency",
        ),
    ]:
        bank_ids = merged[f"{role}_bank_id"]

        require(
            bank_ids.map(bank_lookup["bank_status"]).eq("ACTIVE"),
            f"Inactive {role} bank",
        )

        require(
            bank_ids.map(bank_lookup["bank_type"]).isin(allowed_types),
            f"Invalid {role} bank type",
        )

        require(
            bank_ids.map(bank_lookup["country"]).eq(merged[country]),
            f"{role} bank country mismatch",
        )

        require(
            bank_ids.map(bank_lookup["currency"]).eq(merged[currency]),
            f"{role} bank currency mismatch",
        )

    print("Bank relationship checks passed!")

    # 5. Validate transaction dates

    transaction_date = (
        merged["transaction_timestamp"]
        .dt.tz_convert("UTC")
        .dt.tz_localize(None)
        .dt.normalize()
    )

    registration_date = pd.to_datetime(merged["registration_date"])

    issued_date = pd.to_datetime(merged["issued_date"])

    expiry_date = pd.to_datetime(merged["expiry_date"])

    onboarding_date = pd.to_datetime(merged["onboarding_date"])

    require(
        transaction_date >= registration_date,
        "Transaction before customer registration",
    )

    require(
        transaction_date >= issued_date,
        "Transaction before card issuance",
    )

    require(
        transaction_date < expiry_date,
        "Transaction using expired card",
    )

    require(
        transaction_date >= onboarding_date,
        "Transaction before merchant onboarding",
    )

    print("Temporal validation checks passed!")

    # 6. Validate FX relationships

    fx_ref = fx_rates[
        [
            "fx_rate_id",
            "rate_date",
            "base_currency",
            "quote_currency",
            "exchange_rate",
        ]
    ].rename(
        columns={
            "exchange_rate": "ref_exchange_rate",
        }
    )

    merged = merged.merge(
        fx_ref,
        on="fx_rate_id",
        how="left",
        validate="many_to_one",
        indicator="fx_match",
    )

    require(
        merged["fx_match"].eq("both"),
        "Invalid FX foreign key",
    )

    transaction_date = (
        merged["transaction_timestamp"]
        .dt.tz_convert("UTC")
        .dt.tz_localize(None)
        .dt.normalize()
    )

    require(
        transaction_date.eq(pd.to_datetime(merged["rate_date"])),
        "FX rate date mismatch",
    )

    require(
        merged["transaction_currency"].eq(merged["base_currency"]),
        "FX base currency mismatch",
    )

    require(
        merged["billing_currency"].eq(merged["quote_currency"]),
        "FX quote currency mismatch",
    )

    expected_rates = merged["ref_exchange_rate"].map(Decimal)

    require(
        merged["exchange_rate"].eq(expected_rates),
        "FX exchange rate mismatch",
    )

    print("FX relationship checks passed!")

    # 7. Recalculate billing amounts

    expected_billing = []

    for row in merged.itertuples(index=False):
        calculated_amount = convert_currency(
            int(row.transaction_amount_minor),
            row.transaction_currency,
            row.billing_currency,
            Decimal(row.ref_exchange_rate),
        )

        expected_billing.append(calculated_amount)

    merged["expected_billing_amount_minor"] = expected_billing

    merged["billing_difference_minor"] = (
        merged["billing_amount_minor"] - merged["expected_billing_amount_minor"]
    )

    require(
        merged["billing_difference_minor"].eq(0),
        "Financial billing amount mismatch",
    )

    print("Financial consistency checks passed!")

    # 8. Verify join cardinality

    if len(merged) != len(transactions):
        raise ValueError("Transaction row count changed")

    print("Join cardinality checks passed!")

    return merged
