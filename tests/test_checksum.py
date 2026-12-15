import hashlib

import pytest

from src.common.checksum import calculate_sha256


def test_correct_checksum(tmp_path):
    file = tmp_path / "sample.txt"
    content = b"Payment transaction data"
    file.write_bytes(content)

    expected = hashlib.sha256(content).hexdigest()

    assert calculate_sha256(file) == expected


def test_unchanged_file(tmp_path):
    file = tmp_path / "sample.txt"
    file.write_text("TXN001,5000")

    hash1 = calculate_sha256(file)
    hash2 = calculate_sha256(file)

    assert hash1 == hash2


def test_modified_file(tmp_path):
    file = tmp_path / "sample.txt"
    file.write_text("TXN001,5000")

    original_hash = calculate_sha256(file)

    file.write_text("TXN001,9000")

    modified_hash = calculate_sha256(file)

    assert original_hash != modified_hash


def test_empty_file(tmp_path):
    file = tmp_path / "empty.txt"
    file.write_bytes(b"")

    expected = hashlib.sha256(b"").hexdigest()

    assert calculate_sha256(file) == expected


def test_different_chunk_sizes(tmp_path):
    file = tmp_path / "sample.txt"
    file.write_bytes(b"Payment data" * 1000)

    hash1 = calculate_sha256(file, chunk_size=10)
    hash2 = calculate_sha256(file, chunk_size=1024)

    assert hash1 == hash2


def test_missing_file(tmp_path):
    file = tmp_path / "missing.txt"

    with pytest.raises(FileNotFoundError):
        calculate_sha256(file)


@pytest.mark.parametrize("chunk_size", [0, -1])
def test_invalid_chunk_size(tmp_path, chunk_size):
    file = tmp_path / "sample.txt"
    file.write_text("Payment data")

    with pytest.raises(ValueError):
        calculate_sha256(file, chunk_size=chunk_size)


def test_checksum_length(tmp_path):
    file = tmp_path / "sample.txt"
    file.write_text("Payment data")

    checksum = calculate_sha256(file)

    assert len(checksum) == 64
