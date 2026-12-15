import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import yaml

from src.common.checksum import calculate_sha256

DATASETS = {
    "customers": {
        "filename": "customers.csv",
        "primary_key": "customer_id",
        "nullable": [],
    },
    "banks": {
        "filename": "banks.csv",
        "primary_key": "bank_id",
        "nullable": [],
    },
    "merchants": {
        "filename": "merchants.csv",
        "primary_key": "merchant_id",
        "nullable": [],
    },
    "cards": {
        "filename": "cards.parquet",
        "primary_key": "card_id",
        "nullable": [],
    },
    "fx_rates": {
        "filename": "fx_rates.csv",
        "primary_key": "fx_rate_id",
        "nullable": [],
    },
    "transactions": {
        "filename": "transactions.parquet",
        "primary_key": "transaction_id",
        "nullable": [],
    },
    "authorizations": {
        "filename": "authorizations.jsonl",
        "primary_key": "authorization_id",
        "nullable": ["authorization_code"],
    },
    "settlements": {
        "filename": "settlements.parquet",
        "primary_key": "settlement_id",
        "nullable": [],
    },
    "refunds": {
        "filename": "refunds.csv",
        "primary_key": "refund_id",
        "nullable": [],
    },
    "disputes": {
        "filename": "disputes.jsonl",
        "primary_key": "dispute_id",
        "nullable": ["resolution_timestamp"],
    },
}


def read_dataset(file_path: Path) -> pd.DataFrame:
    """Read a supported source file."""

    if file_path.suffix == ".csv":
        return pd.read_csv(file_path)

    if file_path.suffix == ".parquet":
        return pd.read_parquet(file_path)

    if file_path.suffix == ".jsonl":
        return pd.read_json(
            file_path,
            lines=True,
            dtype=False,
        )

    raise ValueError(f"Unsupported file format: {file_path.suffix}")


def profile_dataset(
    dataset_name: str,
    df: pd.DataFrame,
    primary_key: str,
    nullable: list[str],
) -> dict:
    """Calculate dataset-level quality metrics."""

    if primary_key not in df.columns:
        raise ValueError(f"{dataset_name}: Missing primary key column")

    row_count, column_count = df.shape

    total_nulls = int(df.isna().sum().sum())

    required_columns = [column for column in df.columns if column not in nullable]

    required_nulls = int(df[required_columns].isna().sum().sum())

    duplicate_rows = int(df.duplicated().sum())

    duplicate_keys = int(df[primary_key].duplicated().sum())

    null_keys = int(df[primary_key].isna().sum())

    total_cells = row_count * column_count

    completeness = (
        (total_cells - total_nulls) / total_cells * 100 if total_cells > 0 else 0.0
    )

    quality_passed = (
        row_count > 0
        and required_nulls == 0
        and duplicate_rows == 0
        and duplicate_keys == 0
        and null_keys == 0
    )

    return {
        "dataset": dataset_name,
        "row_count": row_count,
        "column_count": column_count,
        "primary_key": primary_key,
        "total_null_values": total_nulls,
        "required_null_values": required_nulls,
        "duplicate_rows": duplicate_rows,
        "duplicate_primary_keys": duplicate_keys,
        "null_primary_keys": null_keys,
        "completeness_pct": round(completeness, 2),
        "quality_status": "PASS" if quality_passed else "FAIL",
    }


def profile_columns(
    dataset_name: str,
    df: pd.DataFrame,
    nullable: list[str],
) -> list[dict]:
    """Calculate individual column statistics."""

    results = []

    for column in df.columns:
        null_count = int(df[column].isna().sum())

        null_percentage = null_count / len(df) * 100 if len(df) > 0 else 0.0

        results.append(
            {
                "dataset": dataset_name,
                "column_name": column,
                "data_type": str(df[column].dtype),
                "nullable": column in nullable,
                "null_count": null_count,
                "null_percentage": round(null_percentage, 2),
                "distinct_values": int(df[column].nunique()),
            }
        )

    return results


def main() -> None:
    with open(
        "config/pipeline.yaml",
        encoding="utf-8",
    ) as file:
        config = yaml.safe_load(file)

    source_dir = Path(config["paths"]["source"])
    report_dir = Path("data/reports")

    report_dir.mkdir(parents=True, exist_ok=True)

    profiled_at = datetime.now(UTC).isoformat()

    dataset_reports = []
    column_reports = []
    manifest_files = []

    print("Starting source data profiling...\n")

    for dataset_name, metadata in DATASETS.items():
        file_path = source_dir / metadata["filename"]

        if not file_path.is_file():
            raise FileNotFoundError(f"Source file missing: {file_path}")

        df = read_dataset(file_path)

        checksum = calculate_sha256(file_path)

        file_size = file_path.stat().st_size

        dataset_report = profile_dataset(
            dataset_name,
            df,
            metadata["primary_key"],
            metadata["nullable"],
        )

        dataset_report.update(
            {
                "filename": file_path.name,
                "file_format": file_path.suffix[1:],
                "file_size_bytes": file_size,
                "profiled_at": profiled_at,
            }
        )

        dataset_reports.append(dataset_report)

        columns = profile_columns(
            dataset_name,
            df,
            metadata["nullable"],
        )

        for column in columns:
            column["profiled_at"] = profiled_at

        column_reports.extend(columns)

        manifest_files.append(
            {
                "dataset": dataset_name,
                "filename": file_path.name,
                "source_path": file_path.as_posix(),
                "file_size_bytes": file_size,
                "sha256": checksum,
                "row_count": len(df),
                "column_count": len(df.columns),
            }
        )

        print(
            f"{dataset_name:20} "
            f"Rows: {len(df):6} | "
            f"Columns: {len(df.columns):2} | "
            f"Quality: "
            f"{dataset_report['quality_status']}"
        )

    quality_df = pd.DataFrame(dataset_reports)
    columns_df = pd.DataFrame(column_reports)

    quality_df.to_csv(
        report_dir / "source_quality_report.csv",
        index=False,
    )

    columns_df.to_csv(
        report_dir / "column_profile_report.csv",
        index=False,
    )

    manifest = {
        "project": config["project"]["name"],
        "generated_at": profiled_at,
        "total_datasets": len(manifest_files),
        "files": manifest_files,
    }

    with (report_dir / "source_manifest.json").open("w", encoding="utf-8") as file:
        json.dump(manifest, file, indent=4)

    failed_count = int(quality_df["quality_status"].eq("FAIL").sum())

    print("\nProfiling summary")
    print("-" * 40)
    print("Total datasets:", len(quality_df))
    print("Total records:", quality_df["row_count"].sum())
    print("Total columns:", len(columns_df))
    print("Failed datasets:", failed_count)
    print("Reports directory:", report_dir)

    if failed_count > 0:
        raise ValueError(f"{failed_count} datasets failed quality checks")

    print("\nSource profiling completed successfully!")


if __name__ == "__main__":
    main()
