import hashlib
import tarfile
from pathlib import Path

import pytest

from backup_tool.checksum import create_checksum
from backup_tool.restore import (
    restore_backup,
    validate_archive_members,
)


def create_test_backup(tmp_path):
    source = tmp_path / "source"
    source.mkdir()

    (source / "hello.txt").write_text("Hello recovery")
    (source / "config.txt").write_text("backup=true")

    archive_path = tmp_path / "backup.tar.gz"

    with tarfile.open(archive_path, "w:gz") as archive:
        archive.add(source, arcname="source")

    checksum_result = create_checksum(archive_path, tmp_path / "checksums")

    return archive_path, Path(checksum_result["checksum_file"])


def test_restore_backup_success(tmp_path):
    archive, checksum = create_test_backup(tmp_path)
    destination = tmp_path / "restored"

    result = restore_backup(archive, checksum, destination)

    assert result["status"] == "RESTORED"
    assert result["files_restored"] == 2
    assert (destination / "source" / "hello.txt").read_text() == "Hello recovery"
    assert (destination / "source" / "config.txt").read_text() == "backup=true"


def test_restore_rejects_existing_destination(tmp_path):
    archive, checksum = create_test_backup(tmp_path)
    destination = tmp_path / "restored"
    destination.mkdir()

    marker = destination / "important.txt"
    marker.write_text("Do not overwrite")

    with pytest.raises(FileExistsError):
        restore_backup(archive, checksum, destination)

    assert marker.read_text() == "Do not overwrite"


def test_restore_rejects_missing_archive(tmp_path):
    destination = tmp_path / "restored"

    with pytest.raises(FileNotFoundError, match="Archive not found"):
        restore_backup(
            tmp_path / "missing.tar.gz", tmp_path / "checksum.sha256", destination
        )


def test_restore_rejects_missing_checksum(tmp_path):
    archive, _ = create_test_backup(tmp_path)
    destination = tmp_path / "restored"

    with pytest.raises(FileNotFoundError, match="Checksum not found"):
        restore_backup(archive, tmp_path / "missing.sha256", destination)


def test_restore_rejects_corrupted_archive(tmp_path):
    archive, checksum = create_test_backup(tmp_path)

    with archive.open("ab") as file:
        file.write(b"corrupted data")

    destination = tmp_path / "restored"

    with pytest.raises(ValueError, match="Checksum mismatch"):
        restore_backup(archive, checksum, destination)

    assert not destination.exists()


def test_validate_archive_rejects_path_traversal(tmp_path):
    archive_path = tmp_path / "malicious.tar.gz"

    with tarfile.open(archive_path, "w:gz") as archive:
        info = tarfile.TarInfo("../outside.txt")
        data = b"malicious content"
        info.size = len(data)

        import io

        archive.addfile(info, io.BytesIO(data))

    with tarfile.open(archive_path, "r:gz") as archive:
        with pytest.raises(ValueError, match="Unsafe archive path"):
            validate_archive_members(archive)


def test_restore_cleans_temporary_directory_on_failure(tmp_path, monkeypatch):
    archive, checksum = create_test_backup(tmp_path)
    destination = tmp_path / "restored"

    def simulate_failure(*args, **kwargs):
        raise RuntimeError("Simulated extraction failure")

    monkeypatch.setattr("backup_tool.restore.shutil.copyfileobj", simulate_failure)

    with pytest.raises(RuntimeError, match="Simulated extraction failure"):
        restore_backup(archive, checksum, destination)

    assert not destination.exists()

    remaining = list(tmp_path.glob(".restore_*"))
    assert remaining == []
