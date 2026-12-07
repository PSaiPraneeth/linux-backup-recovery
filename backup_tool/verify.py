
import hashlib
import hmac
import tarfile
from pathlib import Path, PurePosixPath

from backup_tool.checksum import calculate_sha256


def verify_archive_contents(archive_path):
    """Read archive contents and reject unsafe member paths."""
    checked_files = 0

    with tarfile.open(archive_path, "r:gz") as archive:
        for member in archive:
            member_path = PurePosixPath(member.name)

            if member_path.is_absolute() or ".." in member_path.parts:
                raise ValueError(
                    f"Unsafe path found in archive: {member.name}"
                )

            if member.issym() or member.islnk():
                raise ValueError(
                    f"Links are not supported by this backup format: {member.name}"
                )

            if member.isfile():
                extracted_file = archive.extractfile(member)

                if extracted_file is None:
                    raise ValueError(f"Cannot read: {member.name}")

                with extracted_file:
                    while extracted_file.read(1024 * 1024):
                        pass

                checked_files += 1

    return checked_files


def verify_backup(archive_path, checksum_path):
    archive_path = Path(archive_path)
    checksum_path = Path(checksum_path)

    if not archive_path.is_file():
        raise FileNotFoundError(f"Archive not found: {archive_path}")

    if not checksum_path.is_file():
        raise FileNotFoundError(f"Checksum not found: {checksum_path}")

    checksum_line = checksum_path.read_text(encoding="utf-8").strip()
    expected_hash = checksum_line.split()[0]

    if len(expected_hash) != 64 or any(
        char not in "0123456789abcdefABCDEF" for char in expected_hash
    ):
        raise ValueError("Invalid SHA-256 checksum file")

    actual_hash = calculate_sha256(archive_path)

    if not hmac.compare_digest(expected_hash.lower(), actual_hash.lower()):
        raise ValueError("Checksum mismatch: archive may be corrupted")

    file_count = verify_archive_contents(archive_path)

    return {
        "status": "VERIFIED",
        "sha256": actual_hash,
        "files_checked": file_count
    }
