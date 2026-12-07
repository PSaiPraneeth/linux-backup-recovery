
import json
import os
import tempfile
from pathlib import Path


def create_manifest(backup_result, checksum_result, source_directory,
                    manifest_directory):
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
        "checksum_file": checksum_result["checksum_file"]
    }

    manifest_path = manifest_directory / (
        f"{backup_result['backup_id']}.json"
    )

    fd, temporary_path = tempfile.mkstemp(
        prefix=".manifest_", dir=manifest_directory
    )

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
