import pandas as pd


def require(condition, message):

    condition = condition.fillna(False)

    if not condition.all():
        failed_rows = int((~condition).sum())

        raise ValueError(f"{message}: {failed_rows} records")


def validate_refund_relationships(
    refunds: pd.DataFrame,
    transactions: pd.DataFrame,
    authorizations: pd.DataFrame,
    settlements: pd.DataFrame,
) -> pd.DataFrame:

    # 1. Prepare transaction reference data

    transaction_ref = transactions[
        [
            "transaction_id",
            "transaction_timestamp",
            "customer_id",
            "merchant_id",
            "transaction_currency",
            "transaction_amount_minor",
        ]
    ].rename(
        columns={
            "customer_id": "ref_customer_id",
            "merchant_id": "ref_merchant_id",
        }
    )

    # 2. Join refunds with transactions

    merged = refunds.merge(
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

    # 3. Validate transaction information

    require(
        merged["customer_id"].eq(merged["ref_customer_id"]),
        "Customer mismatch",
    )

    require(
        merged["merchant_id"].eq(merged["ref_merchant_id"]),
        "Merchant mismatch",
    )

    require(
        merged["refund_currency"].eq(merged["transaction_currency"]),
        "Refund currency mismatch",
    )

    require(
        merged["original_amount_minor"].eq(merged["transaction_amount_minor"]),
        "Original transaction amount mismatch",
    )

    print("Transaction consistency checks passed!")

    # 4. Join authorization reference data

    authorization_ref = authorizations[
        [
            "transaction_id",
            "authorization_status",
        ]
    ]

    merged = merged.merge(
        authorization_ref,
        on="transaction_id",
        how="left",
        indicator="authorization_match",
        validate="many_to_one",
    )

    require(
        merged["authorization_match"].eq("both"),
        "Missing authorization",
    )

    require(
        merged["authorization_status"].eq("APPROVED"),
        "Refund for non-approved transaction",
    )

    print("Authorization checks passed!")

    # 5. Aggregate settlement records

    settlement_ref = (
        settlements[settlements["settlement_status"].eq("SETTLED")]
        .groupby(
            "transaction_id",
            as_index=False,
        )
        .agg(
            latest_settlement_timestamp=(
                "settlement_timestamp",
                "max",
            )
        )
    )

    # 6. Join settlement reference data

    merged = merged.merge(
        settlement_ref,
        on="transaction_id",
        how="left",
        indicator="settlement_match",
        validate="many_to_one",
    )

    require(
        merged["settlement_match"].eq("both"),
        "Refund without settlement",
    )

    print("Settlement eligibility checks passed!")

    # 7. Validate timestamp sequence

    require(
        merged["refund_timestamp"] > merged["latest_settlement_timestamp"],
        "Refund before or at settlement",
    )

    require(
        merged["refund_timestamp"] > merged["transaction_timestamp"],
        "Refund before or at transaction",
    )

    print("Timestamp consistency checks passed!")

    # 8. Validate financial amounts

    require(
        merged["refund_amount_minor"].gt(0),
        "Invalid refund amount",
    )

    require(
        merged["refund_amount_minor"].le(merged["transaction_amount_minor"]),
        "Refund exceeds transaction amount",
    )

    require(
        merged["refund_type"].ne("FULL")
        | merged["refund_amount_minor"].eq(merged["transaction_amount_minor"]),
        "Invalid full refund amount",
    )

    require(
        merged["refund_type"].ne("PARTIAL")
        | merged["refund_amount_minor"].lt(merged["transaction_amount_minor"]),
        "Invalid partial refund amount",
    )

    print("Individual refund amount checks passed!")

    # 9. Calculate cumulative completed refunds

    completed = merged[merged["refund_status"].eq("COMPLETED")]

    cumulative_refunds = completed.groupby(
        "transaction_id",
        as_index=False,
    ).agg(
        total_refunded_minor=(
            "refund_amount_minor",
            "sum",
        ),
        transaction_amount_minor=(
            "transaction_amount_minor",
            "first",
        ),
    )

    require(
        cumulative_refunds["total_refunded_minor"].le(
            cumulative_refunds["transaction_amount_minor"]
        ),
        "Cumulative refunds exceed original amount",
    )

    print("Cumulative refund checks passed!")

    # 10. Verify join cardinality

    if len(merged) != len(refunds):
        raise ValueError("Refund row count changed")

    print("Join cardinality checks passed!")

    return merged
