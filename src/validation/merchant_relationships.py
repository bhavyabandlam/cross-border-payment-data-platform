import pandas as pd


def validate_merchant_relationships(
    merchants: pd.DataFrame, banks: pd.DataFrame
) -> pd.DataFrame:

    # Merge merchant and bank records
    merged = merchants.merge(
        banks,
        left_on="acquiring_bank_id",
        right_on="bank_id",
        how="left",
        suffixes=("_merchant", "_bank"),
        indicator=True,
        validate="many_to_one",
    )

    # Foreign key validation
    if merged["_merge"].eq("left_only").any():
        raise ValueError("Invalid foreign key")

    # Country consistency
    if not merged["country_merchant"].eq(merged["country_bank"]).all():
        raise ValueError("Country mismatch")

    # Currency consistency
    if not merged["currency_merchant"].eq(merged["currency_bank"]).all():
        raise ValueError("Currency mismatch")

    # Bank status validation
    if not merged["bank_status"].eq("ACTIVE").all():
        raise ValueError("Inactive acquiring bank")

    # Bank eligibility validation
    if not merged["bank_type"].isin(["ACQUIRER", "BOTH"]).all():
        raise ValueError("Invalid acquiring bank type")

    return merged
