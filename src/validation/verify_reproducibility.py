import json
from pathlib import Path

from src.common.checksum import calculate_sha256


def main() -> None:
    baseline_path = Path("data/reproducibility/baseline/source_manifest.json")

    with baseline_path.open("r", encoding="utf-8") as file:
        manifest = json.load(file)

    matched = 0
    mismatched = 0

    print("Starting reproducibility verification...\n")

    for metadata in manifest["files"]:
        file_path = Path(metadata["source_path"])

        expected_hash = metadata["sha256"]
        actual_hash = calculate_sha256(file_path)

        if expected_hash == actual_hash:
            status = "MATCH"
            matched += 1
        else:
            status = "MISMATCH"
            mismatched += 1

        print(f"{metadata['dataset']:20} | {status}")

    print("\nReproducibility summary")
    print("-" * 40)
    print("Total datasets:", matched + mismatched)
    print("Matched:", matched)
    print("Mismatched:", mismatched)

    if mismatched > 0:
        raise ValueError("Data reproducibility verification failed")

    print("\nAll datasets reproduced successfully!")


if __name__ == "__main__":
    main()
