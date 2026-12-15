import pandas as pd


def require(condition, message):

    condition = condition.fillna(False)

    if not condition.all():
        failed_rows = int((~condition).sum())

        raise ValueError(f"{message}: {failed_rows} records")


def validate_settlement_relationships(
    settlements: pd.DataFrame,
    transactions: pd.DataFrame,
    authorizations: pd.DataFrame,
) -> pd.DataFrame:

    # 1. Prepare transaction reference data

    transaction_ref = transactions[
        [
            "transaction_id",
            "transaction_timestamp",
            "merchant_id",
            "acquiring_bank_id",
            "transaction_currency",
            "transaction_amount_minor",
            "transaction_type",
        ]
    ].rename(
        columns={
            "merchant_id": "ref_merchant_id",
            "acquiring_bank_id": "ref_acquiring_bank_id",
        }
    )

    # 2. Join settlements with transactions

    merged = settlements.merge(
        transaction_ref,
        on="transaction_id",
        how="left",
        indicator="transaction_match",
        validate="many_to_one",
    )

    require(
        merged["transaction_match"].eq("both"),
        "Invalid transaction foreign key",
    )

    print("Transaction foreign key checks passed!")

    # 3. Validate transaction reference values

    require(
        merged["merchant_id"].eq(merged["ref_merchant_id"]),
        "Merchant mismatch",
    )

    require(
        merged["acquiring_bank_id"].eq(merged["ref_acquiring_bank_id"]),
        "Acquiring bank mismatch",
    )

    require(
        merged["settlement_currency"].eq(merged["transaction_currency"]),
        "Settlement currency mismatch",
    )

    require(
        merged["gross_amount_minor"].eq(merged["transaction_amount_minor"]),
        "Gross amount mismatch",
    )

    print("Transaction consistency checks passed!")

    # 4. Prepare authorization reference data

    authorization_ref = authorizations[
        [
            "authorization_id",
            "transaction_id",
            "authorization_timestamp",
            "authorization_status",
        ]
    ].rename(
        columns={
            "transaction_id": "ref_auth_transaction_id",
        }
    )

    # 5. Join with authorization records

    merged = merged.merge(
        authorization_ref,
        on="authorization_id",
        how="left",
        indicator="authorization_match",
        validate="many_to_one",
    )

    require(
        merged["authorization_match"].eq("both"),
        "Invalid authorization foreign key",
    )

    require(
        merged["transaction_id"].eq(merged["ref_auth_transaction_id"]),
        "Authorization transaction mismatch",
    )

    require(
        merged["authorization_status"].eq("APPROVED"),
        "Settlement for non-approved transaction",
    )

    print("Authorization relationship checks passed!")

    # 6. Validate timestamp sequence

    require(
        merged["settlement_timestamp"] >= merged["authorization_timestamp"],
        "Settlement before authorization",
    )

    require(
        merged["settlement_timestamp"] >= merged["transaction_timestamp"],
        "Settlement before transaction",
    )

    print("Timestamp consistency checks passed!")

    # 7. Verify join cardinality

    if len(merged) != len(settlements):
        raise ValueError("Settlement row count changed")

    print("Join cardinality checks passed!")

    return merged
