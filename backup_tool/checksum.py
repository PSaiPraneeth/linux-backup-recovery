
import hashlib
import os
import tempfile
from pathlib import Path


def calculate_sha256(file_path):
    """Calculate SHA-256 without loading the entire file into memory."""
    file_path = Path(file_path)

    if not file_path.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")

    sha256 = hashlib.sha256()

    with file_path.open("rb") as file:
        while True:
            chunk = file.read(1024 * 1024)  # Read 1 MB at a time
            if not chunk:
                break
            sha256.update(chunk)

    return sha256.hexdigest()


def create_checksum(archive_path, checksum_directory):
    archive_path = Path(archive_path).resolve()
    checksum_directory = Path(checksum_directory).resolve()

    checksum_directory.mkdir(parents=True, exist_ok=True)

    checksum = calculate_sha256(archive_path)
    checksum_path = checksum_directory / f"{archive_path.name}.sha256"

    # Write to a temporary file before publishing the checksum.
    fd, temporary_path = tempfile.mkstemp(
        prefix=".checksum_", dir=checksum_directory
    )

    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            file.write(f"{checksum}  {archive_path.name}\n")

        os.replace(temporary_path, checksum_path)

    except Exception:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)
        raise

    return {
        "checksum": checksum,
        "checksum_file": str(checksum_path)
    }
