import json
from pathlib import Path

import pytest

from src.common.checksum import calculate_sha256
from src.validation.verify_manifest import (
    verify_file,
    verify_manifest,
)


@pytest.fixture
def source_metadata(tmp_path):
    file_path = tmp_path / "transactions.csv"

    file_path.write_text(
        "transaction_id,amount\nTXN001,5000\n",
        encoding="utf-8",
    )

    return {
        "dataset": "transactions",
        "filename": file_path.name,
        "source_path": str(file_path),
        "file_size_bytes": file_path.stat().st_size,
        "sha256": calculate_sha256(file_path),
    }


@pytest.fixture
def manifest_path(tmp_path, source_metadata):
    path = tmp_path / "source_manifest.json"

    manifest = {
        "total_datasets": 1,
        "files": [source_metadata],
    }

    path.write_text(
        json.dumps(manifest),
        encoding="utf-8",
    )

    return path


def test_valid_source_file(source_metadata):
    result = verify_file(source_metadata)

    assert result["status"] == "PASS"


def test_missing_source_file(source_metadata):
    path = Path(source_metadata["source_path"])
    path.unlink()

    result = verify_file(source_metadata)

    assert result["status"] == "FAIL"
    assert result["reason"] == "Source file missing"


def test_file_size_mismatch(source_metadata):
    path = Path(source_metadata["source_path"])

    with path.open("a", encoding="utf-8") as file:
        file.write("TXN002,9000\n")

    result = verify_file(source_metadata)

    assert result["status"] == "FAIL"
    assert result["reason"] == "File size mismatch"


def test_checksum_mismatch(source_metadata):
    path = Path(source_metadata["source_path"])

    content = path.read_text(encoding="utf-8")
    modified = content.replace("5000", "9000")

    path.write_text(modified, encoding="utf-8")

    assert path.stat().st_size == source_metadata["file_size_bytes"]

    result = verify_file(source_metadata)

    assert result["status"] == "FAIL"
    assert result["reason"] == "SHA-256 checksum mismatch"


def test_valid_manifest(manifest_path):
    results = verify_manifest(manifest_path)

    assert len(results) == 1
    assert results[0]["status"] == "PASS"


def test_empty_manifest(manifest_path):
    manifest = {
        "total_datasets": 0,
        "files": [],
    }

    manifest_path.write_text(
        json.dumps(manifest),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Manifest contains no files",
    ):
        verify_manifest(manifest_path)


def test_manifest_count_mismatch(
    manifest_path,
    source_metadata,
):
    manifest = {
        "total_datasets": 2,
        "files": [source_metadata],
    }

    manifest_path.write_text(
        json.dumps(manifest),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Manifest dataset count mismatch",
    ):
        verify_manifest(manifest_path)


def test_duplicate_datasets(
    manifest_path,
    source_metadata,
):
    manifest = {
        "total_datasets": 2,
        "files": [
            source_metadata,
            source_metadata,
        ],
    }

    manifest_path.write_text(
        json.dumps(manifest),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Duplicate datasets in manifest",
    ):
        verify_manifest(manifest_path)


def test_missing_manifest(tmp_path):
    path = tmp_path / "missing.json"

    with pytest.raises(FileNotFoundError):
        verify_manifest(path)


def test_invalid_json(manifest_path):
    manifest_path.write_text(
        "invalid json",
        encoding="utf-8",
    )

    with pytest.raises(json.JSONDecodeError):
        verify_manifest(manifest_path)
