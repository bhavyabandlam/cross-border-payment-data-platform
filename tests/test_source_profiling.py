import pandas as pd
import pytest

from src.validation.profile_sources import (
    profile_columns,
    profile_dataset,
    read_dataset,
)


@pytest.fixture
def valid_transactions():
    return pd.DataFrame(
        {
            "transaction_id": [
                "TXN001",
                "TXN002",
                "TXN003",
            ],
            "amount": [1000, 2000, 3000],
            "currency": ["INR", "USD", "EUR"],
        }
    )


def test_valid_dataset(valid_transactions):
    result = profile_dataset(
        "transactions",
        valid_transactions,
        "transaction_id",
        [],
    )

    assert result["quality_status"] == "PASS"
    assert result["row_count"] == 3
    assert result["column_count"] == 3
    assert result["completeness_pct"] == 100.0


def test_missing_required_value(valid_transactions):
    valid_transactions.loc[0, "amount"] = None

    result = profile_dataset(
        "transactions",
        valid_transactions,
        "transaction_id",
        [],
    )

    assert result["required_null_values"] == 1
    assert result["quality_status"] == "FAIL"


def test_nullable_column(valid_transactions):
    valid_transactions.loc[0, "amount"] = None

    result = profile_dataset(
        "transactions",
        valid_transactions,
        "transaction_id",
        ["amount"],
    )

    assert result["total_null_values"] == 1
    assert result["required_null_values"] == 0
    assert result["quality_status"] == "PASS"


def test_duplicate_primary_key(valid_transactions):
    valid_transactions.loc[1, "transaction_id"] = "TXN001"

    result = profile_dataset(
        "transactions",
        valid_transactions,
        "transaction_id",
        [],
    )

    assert result["duplicate_primary_keys"] == 1
    assert result["quality_status"] == "FAIL"


def test_duplicate_rows(valid_transactions):
    df = pd.concat(
        [
            valid_transactions,
            valid_transactions.iloc[[0]],
        ],
        ignore_index=True,
    )

    result = profile_dataset(
        "transactions",
        df,
        "transaction_id",
        [],
    )

    assert result["duplicate_rows"] == 1
    assert result["quality_status"] == "FAIL"


def test_null_primary_key(valid_transactions):
    valid_transactions.loc[0, "transaction_id"] = None

    result = profile_dataset(
        "transactions",
        valid_transactions,
        "transaction_id",
        [],
    )

    assert result["null_primary_keys"] == 1
    assert result["quality_status"] == "FAIL"


def test_missing_primary_key_column(valid_transactions):
    df = valid_transactions.drop(columns=["transaction_id"])

    with pytest.raises(ValueError):
        profile_dataset(
            "transactions",
            df,
            "transaction_id",
            [],
        )


def test_empty_dataset(valid_transactions):
    df = valid_transactions.iloc[0:0]

    result = profile_dataset(
        "transactions",
        df,
        "transaction_id",
        [],
    )

    assert result["row_count"] == 0
    assert result["quality_status"] == "FAIL"


def test_completeness_calculation(valid_transactions):
    valid_transactions.loc[0, "amount"] = None

    result = profile_dataset(
        "transactions",
        valid_transactions,
        "transaction_id",
        [],
    )

    assert result["completeness_pct"] == 88.89


def test_column_profile_count(valid_transactions):
    result = profile_columns(
        "transactions",
        valid_transactions,
        [],
    )

    assert len(result) == 3


def test_column_null_statistics(valid_transactions):
    valid_transactions.loc[0, "amount"] = None

    result = profile_columns(
        "transactions",
        valid_transactions,
        ["amount"],
    )

    amount_profile = next(
        column for column in result if column["column_name"] == "amount"
    )

    assert amount_profile["null_count"] == 1
    assert amount_profile["null_percentage"] == 33.33
    assert amount_profile["nullable"] is True


def test_distinct_values(valid_transactions):
    valid_transactions["currency"] = [
        "INR",
        "INR",
        "USD",
    ]

    result = profile_columns(
        "transactions",
        valid_transactions,
        [],
    )

    currency_profile = next(
        column for column in result if column["column_name"] == "currency"
    )

    assert currency_profile["distinct_values"] == 2


def test_empty_column_profile(valid_transactions):
    df = valid_transactions.iloc[0:0]

    result = profile_columns(
        "transactions",
        df,
        [],
    )

    assert len(result) == 3

    for column in result:
        assert column["null_count"] == 0
        assert column["null_percentage"] == 0.0
        assert column["distinct_values"] == 0


@pytest.mark.parametrize(
    "file_format",
    ["csv", "parquet", "jsonl"],
)
def test_read_supported_formats(
    tmp_path,
    valid_transactions,
    file_format,
):
    file_path = tmp_path / f"sample.{file_format}"

    if file_format == "csv":
        valid_transactions.to_csv(
            file_path,
            index=False,
        )

    elif file_format == "parquet":
        valid_transactions.to_parquet(
            file_path,
            index=False,
        )

    elif file_format == "jsonl":
        valid_transactions.to_json(
            file_path,
            orient="records",
            lines=True,
        )

    result = read_dataset(file_path)

    assert result.shape == (3, 3)

    pd.testing.assert_frame_equal(
        result,
        valid_transactions,
        check_dtype=False,
    )


def test_unsupported_file_format(tmp_path):
    file_path = tmp_path / "sample.txt"
    file_path.write_text("Payment data")

    with pytest.raises(ValueError):
        read_dataset(file_path)


def test_authorization_response_code(tmp_path):
    file_path = tmp_path / "authorizations.jsonl"

    df = pd.DataFrame({"response_code": ["00", "05", "51"]})

    df.to_json(
        file_path,
        orient="records",
        lines=True,
    )

    result = read_dataset(file_path)

    assert result["response_code"].tolist() == [
        "00",
        "05",
        "51",
    ]
