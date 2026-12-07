import hashlib
import tarfile
from pathlib import Path

import pytest

from backup_tool.checksum import (
    calculate_sha256,
    create_checksum,
)

from backup_tool.verify import (
    verify_archive_contents,
    verify_backup,
)


def create_test_archive(tmp_path):
    source = tmp_path / "source"
    source.mkdir()

    (source / "hello.txt").write_text("Hello backup")

    archive_path = tmp_path / "backup.tar.gz"

    with tarfile.open(archive_path, "w:gz") as archive:
        archive.add(source, arcname="source")

    return archive_path


def test_calculate_sha256(tmp_path):
    file_path = tmp_path / "test.txt"
    content = b"Hello SHA256"

    file_path.write_bytes(content)

    expected = hashlib.sha256(content).hexdigest()

    assert calculate_sha256(file_path) == expected


def test_calculate_sha256_missing_file(tmp_path):
    file_path = tmp_path / "missing.txt"

    with pytest.raises(FileNotFoundError):
        calculate_sha256(file_path)


def test_create_checksum_success(tmp_path):
    archive_path = create_test_archive(tmp_path)
    checksum_directory = tmp_path / "checksums"

    result = create_checksum(archive_path, checksum_directory)

    checksum_file = Path(result["checksum_file"])

    assert checksum_file.exists()
    assert len(result["checksum"]) == 64
    assert archive_path.name in checksum_file.read_text()


def test_verify_archive_contents_success(tmp_path):
    archive_path = create_test_archive(tmp_path)

    result = verify_archive_contents(archive_path)

    assert result == 1


def test_verify_backup_success(tmp_path):
    archive_path = create_test_archive(tmp_path)

    checksum_result = create_checksum(archive_path, tmp_path / "checksums")

    result = verify_backup(archive_path, checksum_result["checksum_file"])

    assert result["status"] == "VERIFIED"
    assert result["files_checked"] == 1


def test_verify_backup_detects_corruption(tmp_path):
    archive_path = create_test_archive(tmp_path)

    checksum_result = create_checksum(archive_path, tmp_path / "checksums")

    with archive_path.open("ab") as file:
        file.write(b"corrupted data")

    with pytest.raises(ValueError, match="Checksum mismatch"):
        verify_backup(archive_path, checksum_result["checksum_file"])


def test_verify_backup_missing_checksum(tmp_path):
    archive_path = create_test_archive(tmp_path)

    with pytest.raises(FileNotFoundError):
        verify_backup(archive_path, tmp_path / "missing.sha256")
