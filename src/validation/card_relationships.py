import pandas as pd


def validate_card_relationships(
    cards: pd.DataFrame, customers: pd.DataFrame, banks: pd.DataFrame
) -> pd.DataFrame:

    # Join cards with customers
    merged = cards.merge(
        customers,
        on="customer_id",
        how="left",
        indicator="customer_match",
        validate="many_to_one",
    )

    if merged["customer_match"].eq("left_only").any():
        raise ValueError("Invalid customer foreign key")

    # Join with banks
    merged = merged.merge(
        banks,
        left_on="issuing_bank_id",
        right_on="bank_id",
        how="left",
        suffixes=("_customer", "_bank"),
        indicator="bank_match",
        validate="many_to_one",
    )

    if merged["bank_match"].eq("left_only").any():
        raise ValueError("Invalid bank foreign key")

    # Customer eligibility
    if not merged["customer_status"].eq("ACTIVE").all():
        raise ValueError("Inactive customer found")

    # Bank eligibility
    if not merged["bank_status"].eq("ACTIVE").all():
        raise ValueError("Inactive issuing bank")

    if not merged["bank_type"].isin(["ISSUER", "BOTH"]).all():
        raise ValueError("Invalid issuing bank type")

    # Country consistency
    if not merged["country_customer"].eq(merged["country_bank"]).all():
        raise ValueError("Country mismatch")

    # Currency consistency
    if not merged["card_currency"].eq(merged["currency_customer"]).all():
        raise ValueError("Customer currency mismatch")

    if not merged["card_currency"].eq(merged["currency_bank"]).all():
        raise ValueError("Bank currency mismatch")

    # Registration and issuance consistency
    registration_dates = pd.to_datetime(merged["registration_date"], errors="raise")

    if registration_dates.isna().any():
        raise ValueError("Missing registration date")

    if not (merged["issued_date"] >= registration_dates).all():
        raise ValueError("Card issued before registration")

    # Expiry status consistency
    reference_date = pd.Timestamp("2026-01-01")

    expired = merged["expiry_date"] <= reference_date

    if not expired.eq(merged["card_status"].eq("EXPIRED")).all():
        raise ValueError("Card expiry status mismatch")

    return merged
