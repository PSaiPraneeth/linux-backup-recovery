import os
import tarfile
import tempfile
import uuid

from pathlib import Path
from datetime import datetime, timezone


def validate_source(source):
    """
    Check whether the source directory is valid.
    """

    source = Path(source).expanduser()

    if not source.exists():
        raise FileNotFoundError(f"Source directory does not exist: {source}")

    if source.is_symlink():
        raise ValueError("Source root cannot be a symbolic link")

    if not source.is_dir():
        raise NotADirectoryError(f"Source is not a directory: {source}")

    if not os.access(source, os.R_OK | os.X_OK):
        raise PermissionError(f"Source directory is not accessible: {source}")

    return source.resolve()


def validate_destination(source, destination):
    """
    Ensure source and backup destination do not overlap.
    """

    destination = Path(destination).expanduser().resolve()

    if destination == source:
        raise ValueError("Source and destination cannot be the same")

    if destination.is_relative_to(source):
        raise ValueError("Backup destination cannot be inside source directory")

    if source.is_relative_to(destination):
        raise ValueError("Source cannot be inside backup destination")

    destination.mkdir(parents=True, exist_ok=True)

    if not os.access(destination, os.W_OK | os.X_OK):
        raise PermissionError(f"Backup destination is not writable: {destination}")

    return destination


def scan_files(source):
    """
    Count regular files and symbolic links.
    Fail if a directory cannot be scanned.
    """

    file_count = 0
    total_size = 0

    def handle_error(error):
        raise error

    for root, directories, files in os.walk(
        source, followlinks=False, onerror=handle_error
    ):
        for name in files:
            path = Path(root) / name

            if path.is_symlink():
                file_count += 1
            elif path.is_file():
                file_count += 1
                total_size += path.stat().st_size

    return file_count, total_size


def snapshot_source(source):
    """
    Capture filesystem metadata before or after backup creation.
    Used to detect changes during the backup process.
    """

    snapshot = {}

    def handle_error(error):
        raise error

    for root, directories, files in os.walk(
        source, followlinks=False, onerror=handle_error
    ):
        current_directory = Path(root)

        for name in ["."] + directories + files:
            path = current_directory if name == "." else current_directory / name

            relative_path = str(path.relative_to(source))

            metadata = path.lstat()

            symlink_target = os.readlink(path) if path.is_symlink() else None

            snapshot[relative_path] = (
                metadata.st_mode,
                metadata.st_size,
                metadata.st_mtime_ns,
                metadata.st_ctime_ns,
                metadata.st_ino,
                metadata.st_dev,
                symlink_target,
            )

    return snapshot


def create_backup(source, destination):
    """
    Create a compressed TAR archive and detect source changes
    during backup creation.
    """

    source = validate_source(source)
    destination = validate_destination(source, destination)

    backup_id = (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        + "_"
        + uuid.uuid4().hex[:8]
    )

    archive_name = f"backup_{backup_id}.tar.gz"
    final_path = destination / archive_name

    # Capture source metadata before backup creation.
    initial_snapshot = snapshot_source(source)

    file_count, original_size = scan_files(source)

    file_descriptor, temporary_path = tempfile.mkstemp(
        prefix=".backup_", suffix=".tmp", dir=destination
    )
    os.close(file_descriptor)

    try:
        # Create compressed TAR archive.
        with tarfile.open(temporary_path, mode="w:gz") as archive:
            archive.add(source, arcname=source.name, recursive=True)

        # Capture source metadata after archive creation.
        final_snapshot = snapshot_source(source)

        if initial_snapshot != final_snapshot:
            raise RuntimeError(
                "Source changed during backup; temporary archive was discarded"
            )

        # Publish only after the consistency check passes.
        os.replace(temporary_path, final_path)

    except Exception:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)
        raise

    return {
        "backup_id": backup_id,
        "archive": str(final_path),
        "file_count": file_count,
        "original_size_bytes": original_size,
        "status": "SUCCESS",
    }
