import pandas as pd


def require(condition, message):

    condition = condition.fillna(False)

    if not condition.all():
        failed_rows = int((~condition).sum())

        raise ValueError(f"{message}: {failed_rows} records")


def validate_dispute_relationships(
    disputes: pd.DataFrame,
    transactions: pd.DataFrame,
    authorizations: pd.DataFrame,
    settlements: pd.DataFrame,
    refunds: pd.DataFrame,
) -> pd.DataFrame:

    # 1. Prepare transaction reference data

    transaction_ref = transactions[
        [
            "transaction_id",
            "transaction_timestamp",
            "customer_id",
            "merchant_id",
            "issuing_bank_id",
            "acquiring_bank_id",
            "card_network",
            "transaction_currency",
            "transaction_amount_minor",
        ]
    ].rename(
        columns={
            "customer_id": "ref_customer_id",
            "merchant_id": "ref_merchant_id",
            "issuing_bank_id": "ref_issuing_bank_id",
            "acquiring_bank_id": "ref_acquiring_bank_id",
            "card_network": "ref_card_network",
        }
    )

    # 2. Join disputes with transactions

    merged = disputes.merge(
        transaction_ref,
        on="transaction_id",
        how="left",
        indicator="transaction_match",
        validate="one_to_one",
    )

    require(
        merged["transaction_match"].eq("both"),
        "Invalid transaction foreign key",
    )

    print("Transaction foreign key checks passed!")

    # 3. Validate reference information

    reference_columns = {
        "customer_id": "ref_customer_id",
        "merchant_id": "ref_merchant_id",
        "issuing_bank_id": "ref_issuing_bank_id",
        "acquiring_bank_id": "ref_acquiring_bank_id",
        "card_network": "ref_card_network",
        "dispute_currency": "transaction_currency",
        "original_amount_minor": "transaction_amount_minor",
    }

    for column, reference in reference_columns.items():
        require(
            merged[column].eq(merged[reference]),
            f"{column} mismatch",
        )

    print("Transaction consistency checks passed!")

    # 4. Validate authorization eligibility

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
        validate="one_to_one",
    )

    require(
        merged["authorization_match"].eq("both"),
        "Missing authorization",
    )

    require(
        merged["authorization_status"].eq("APPROVED"),
        "Dispute for non-approved transaction",
    )

    print("Authorization checks passed!")

    # 5. Aggregate settlement reference data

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

    merged = merged.merge(
        settlement_ref,
        on="transaction_id",
        how="left",
        indicator="settlement_match",
        validate="one_to_one",
    )

    require(
        merged["settlement_match"].eq("both"),
        "Dispute without settlement",
    )

    require(
        merged["dispute_timestamp"] > merged["latest_settlement_timestamp"],
        "Dispute before or at settlement",
    )

    require(
        merged["dispute_timestamp"] > merged["transaction_timestamp"],
        "Dispute before or at transaction",
    )

    print("Settlement eligibility checks passed!")

    # 6. Independently calculate completed refunds

    completed_refunds = refunds[refunds["refund_status"].eq("COMPLETED")]

    refund_summary = completed_refunds.groupby(
        "transaction_id",
        as_index=False,
    ).agg(
        actual_refunded_minor=(
            "refund_amount_minor",
            "sum",
        ),
        latest_refund_timestamp=(
            "refund_timestamp",
            "max",
        ),
    )

    merged = merged.merge(
        refund_summary,
        on="transaction_id",
        how="left",
        validate="one_to_one",
    )

    merged["actual_refunded_minor"] = (
        merged["actual_refunded_minor"].fillna(0).astype("int64")
    )

    require(
        merged["previously_refunded_minor"].eq(merged["actual_refunded_minor"]),
        "Previously refunded amount mismatch",
    )

    require(
        merged["latest_refund_timestamp"].isna()
        | (merged["dispute_timestamp"] > merged["latest_refund_timestamp"]),
        "Dispute before or at completed refund",
    )

    print("Refund consistency checks passed!")

    # 7. Calculate remaining disputable balance

    merged["remaining_disputable_minor"] = (
        merged["transaction_amount_minor"] - merged["actual_refunded_minor"]
    )

    require(
        merged["remaining_disputable_minor"].gt(0),
        "No remaining disputable balance",
    )

    require(
        merged["dispute_amount_minor"].gt(0),
        "Invalid dispute amount",
    )

    require(
        merged["dispute_amount_minor"].le(merged["remaining_disputable_minor"]),
        "Dispute exceeds remaining balance",
    )

    print("Dispute financial amount checks passed!")

    # 8. Validate chargeback amounts

    expected_chargeback = merged["dispute_amount_minor"].where(
        merged["dispute_status"].eq("CUSTOMER_WON"),
        0,
    )

    require(
        merged["chargeback_amount_minor"].eq(expected_chargeback),
        "Invalid chargeback amount",
    )

    merged["total_final_reversal_minor"] = (
        merged["actual_refunded_minor"] + merged["chargeback_amount_minor"]
    )

    require(
        merged["total_final_reversal_minor"].le(merged["transaction_amount_minor"]),
        "Total reversals exceed original amount",
    )

    print("Chargeback financial checks passed!")

    # 9. Validate resolution timestamps

    resolved = merged["dispute_status"].isin(["CUSTOMER_WON", "MERCHANT_WON"])

    require(
        resolved.eq(merged["resolution_timestamp"].notna()),
        "Invalid resolution timestamp presence",
    )

    require(
        merged["resolution_timestamp"].isna()
        | (merged["resolution_timestamp"] > merged["dispute_timestamp"]),
        "Resolution before or at dispute",
    )

    print("Resolution timestamp checks passed!")

    # 10. Verify join cardinality

    if len(merged) != len(disputes):
        raise ValueError("Dispute row count changed")

    print("Join cardinality checks passed!")

    return merged
