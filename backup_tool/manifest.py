from .checksum import calculate_sha256
import json
import os
import tempfile
from pathlib import Path


def create_manifest(
    backup_result, checksum_result, source_directory, manifest_directory
):
    manifest_directory = Path(manifest_directory)
    manifest_directory.mkdir(parents=True, exist_ok=True)

    archive_path = Path(backup_result["archive"])

    manifest = {
        "backup_id": backup_result["backup_id"],
        "status": backup_result["status"],
        "source_directory": str(Path(source_directory).resolve()),
        "archive": str(archive_path.resolve()),
        "archive_size_bytes": archive_path.stat().st_size,
        "original_size_bytes": backup_result["original_size_bytes"],
        "file_count": backup_result["file_count"],
        "checksum_algorithm": "SHA-256",
        "checksum": checksum_result["checksum"],
        "checksum_file": checksum_result["checksum_file"],
    }

    manifest_path = manifest_directory / (f"{backup_result['backup_id']}.json")

    fd, temporary_path = tempfile.mkstemp(prefix=".manifest_", dir=manifest_directory)

    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(manifest, file, indent=4)
            file.write("\n")

        os.replace(temporary_path, manifest_path)

    except Exception:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)
        raise

    return str(manifest_path)


def validate_manifest(manifest_path):
    """
    Load and validate a backup manifest.

    Returns the validated manifest dictionary.
    Raises ValueError if the manifest is invalid.
    """

    manifest_path = Path(manifest_path)

    if not manifest_path.is_file():
        raise ValueError(f"Manifest does not exist: {manifest_path}")

    try:
        with manifest_path.open("r", encoding="utf-8") as file:
            manifest = json.load(file)

    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ValueError(f"Invalid manifest JSON: {error}") from error

    if not isinstance(manifest, dict):
        raise ValueError("Manifest must contain a JSON object.")

    required_fields = {
        "backup_id",
        "status",
        "source_directory",
        "archive",
        "archive_size_bytes",
        "original_size_bytes",
        "file_count",
        "checksum_algorithm",
        "checksum",
        "checksum_file",
    }

    missing_fields = required_fields - manifest.keys()

    if missing_fields:
        raise ValueError(f"Manifest missing fields: {sorted(missing_fields)}")

    if not isinstance(manifest["backup_id"], str) or not manifest["backup_id"].strip():
        raise ValueError("Invalid backup ID.")

    if manifest["status"] != "SUCCESS":
        raise ValueError("Backup status is not SUCCESS.")

    if manifest["checksum_algorithm"] != "SHA-256":
        raise ValueError("Unsupported checksum algorithm.")

    checksum = manifest["checksum"]

    if (
        not isinstance(checksum, str)
        or len(checksum) != 64
        or any(character not in "0123456789abcdefABCDEF" for character in checksum)
    ):
        raise ValueError("Invalid SHA-256 checksum.")

    for field in (
        "archive_size_bytes",
        "original_size_bytes",
        "file_count",
    ):
        value = manifest[field]

        if type(value) is not int or value < 0:
            raise ValueError(f"Invalid manifest field: {field}")

    for field in (
        "source_directory",
        "archive",
        "checksum_file",
    ):
        if not isinstance(manifest[field], str) or not manifest[field].strip():
            raise ValueError(f"Invalid manifest field: {field}")

    return manifest


def verify_manifest_archive(manifest_path, archive_path):
    """
    Verify an archive against the size and SHA-256
    recorded in its manifest.
    """

    manifest = validate_manifest(manifest_path)
    archive_path = Path(archive_path)

    if not archive_path.is_file():
        raise FileNotFoundError(f"Archive not found: {archive_path}")

    actual_size = archive_path.stat().st_size

    if actual_size != manifest["archive_size_bytes"]:
        raise ValueError(
            "Archive size mismatch: "
            f"expected {manifest['archive_size_bytes']}, "
            f"got {actual_size}"
        )

    actual_checksum = calculate_sha256(archive_path)

    if actual_checksum.lower() != manifest["checksum"].lower():
        raise ValueError("Archive SHA-256 does not match manifest.")

    return {
        "status": "VERIFIED",
        "archive_size_bytes": actual_size,
        "checksum": actual_checksum,
    }
