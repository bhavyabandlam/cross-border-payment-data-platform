import pandas as pd

from src.validation.schemas.authorization_schema import (
    RESPONSE_REASONS,
)


def require(condition, message):

    condition = condition.fillna(False)

    if not condition.all():
        failed_rows = int((~condition).sum())

        raise ValueError(f"{message}: {failed_rows} records")


def validate_authorization_relationships(
    authorizations: pd.DataFrame,
    transactions: pd.DataFrame,
    min_latency_ms: int,
    max_latency_ms: int,
) -> pd.DataFrame:

    # 1. Validate response code and status

    approved = authorizations["authorization_status"].eq("APPROVED")

    require(
        approved.eq(authorizations["response_code"].eq("00")),
        "Response code and status mismatch",
    )

    expected_reasons = authorizations["response_code"].map(RESPONSE_REASONS)

    require(
        authorizations["response_reason"].eq(expected_reasons),
        "Response reason mismatch",
    )

    print("Response code checks passed!")

    # 2. Validate financial amounts

    expected_amounts = authorizations["requested_amount_minor"].where(approved, 0)

    require(
        authorizations["authorized_amount_minor"].eq(expected_amounts),
        "Authorized amount mismatch",
    )

    print("Authorized amount checks passed!")

    # 3. Validate authorization codes

    require(
        authorizations["authorization_code"].notna().eq(approved),
        "Authorization code presence mismatch",
    )

    approved_codes = authorizations.loc[
        approved,
        "authorization_code",
    ]

    if not approved_codes.is_unique:
        raise ValueError("Duplicate authorization codes")

    print("Authorization code checks passed!")

    # 4. Prepare transaction reference data

    transaction_ref = transactions[
        [
            "transaction_id",
            "transaction_timestamp",
            "issuing_bank_id",
            "card_network",
            "billing_amount_minor",
            "billing_currency",
        ]
    ].rename(
        columns={
            "issuing_bank_id": "ref_issuing_bank_id",
            "card_network": "ref_card_network",
        }
    )

    # 5. Perform one-to-one join

    merged = authorizations.merge(
        transaction_ref,
        on="transaction_id",
        how="outer",
        indicator="transaction_match",
        validate="one_to_one",
    )

    require(
        merged["transaction_match"].eq("both"),
        "Missing transaction or authorization",
    )

    print("Transaction foreign key checks passed!")

    # 6. Validate reference values

    require(
        merged["issuing_bank_id"].eq(merged["ref_issuing_bank_id"]),
        "Issuing bank mismatch",
    )

    require(
        merged["card_network"].eq(merged["ref_card_network"]),
        "Card network mismatch",
    )

    require(
        merged["requested_amount_minor"].eq(merged["billing_amount_minor"]),
        "Requested amount mismatch",
    )

    require(
        merged["authorization_currency"].eq(merged["billing_currency"]),
        "Authorization currency mismatch",
    )

    print("Transaction consistency checks passed!")

    # 7. Validate authorization latency

    require(
        merged["response_latency_ms"].between(
            min_latency_ms,
            max_latency_ms,
        ),
        "Latency outside configured range",
    )

    expected_timestamp = merged["transaction_timestamp"] + pd.to_timedelta(
        merged["response_latency_ms"],
        unit="ms",
    )

    require(
        merged["authorization_timestamp"].eq(expected_timestamp),
        "Authorization timestamp mismatch",
    )

    print("Timestamp and latency checks passed!")

    # 8. Verify final row count

    if len(merged) != len(transactions):
        raise ValueError("Authorization row count mismatch")

    print("One-to-one cardinality checks passed!")

    return merged
