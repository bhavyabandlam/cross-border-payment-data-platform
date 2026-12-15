import json
from pathlib import Path

from src.common.checksum import calculate_sha256


def verify_file(metadata: dict) -> dict:
    """Verify a source file against manifest metadata."""

    file_path = Path(metadata["source_path"])

    result = {
        "dataset": metadata["dataset"],
        "filename": metadata["filename"],
        "status": "PASS",
        "reason": "File integrity verified",
    }

    if not file_path.is_file():
        result["status"] = "FAIL"
        result["reason"] = "Source file missing"
        return result

    actual_size = file_path.stat().st_size
    expected_size = metadata["file_size_bytes"]

    if actual_size != expected_size:
        result["status"] = "FAIL"
        result["reason"] = "File size mismatch"
        return result

    actual_checksum = calculate_sha256(file_path)
    expected_checksum = metadata["sha256"]

    if actual_checksum != expected_checksum:
        result["status"] = "FAIL"
        result["reason"] = "SHA-256 checksum mismatch"
        return result

    return result


def verify_manifest(manifest_path: Path) -> list[dict]:
    """Verify all source files listed in a manifest."""

    with manifest_path.open("r", encoding="utf-8") as file:
        manifest = json.load(file)

    files = manifest["files"]

    if not files:
        raise ValueError("Manifest contains no files")

    if manifest["total_datasets"] != len(files):
        raise ValueError("Manifest dataset count mismatch")

    dataset_names = [metadata["dataset"] for metadata in files]

    if len(dataset_names) != len(set(dataset_names)):
        raise ValueError("Duplicate datasets in manifest")

    results = []

    for metadata in files:
        result = verify_file(metadata)
        results.append(result)

    return results


def main() -> None:
    manifest_path = Path("data/reports/source_manifest.json")

    print("Starting manifest integrity verification...\n")

    results = verify_manifest(manifest_path)

    for result in results:
        print(f"{result['dataset']:20} | {result['status']:4} | {result['reason']}")

    passed = sum(result["status"] == "PASS" for result in results)

    failed = sum(result["status"] == "FAIL" for result in results)

    print("\nIntegrity verification summary")
    print("-" * 40)
    print("Total files:", len(results))
    print("Passed:", passed)
    print("Failed:", failed)

    if failed > 0:
        raise ValueError(f"Integrity verification failed for {failed} files")

    print("\nAll source file integrity checks passed!")


if __name__ == "__main__":
    main()
