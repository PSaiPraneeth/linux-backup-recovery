
import tarfile
from pathlib import Path

import pytest

from backup_tool.backup import (
    validate_source,
    validate_destination,
    scan_files,
    create_backup,
)


def test_validate_source_success(tmp_path):
    source = tmp_path / "source"
    source.mkdir()

    result = validate_source(source)

    assert result == source.resolve()


def test_validate_source_missing_directory(tmp_path):
    source = tmp_path / "missing"

    with pytest.raises(FileNotFoundError):
        validate_source(source)


def test_validate_source_file_instead_of_directory(tmp_path):
    source = tmp_path / "file.txt"
    source.write_text("test")

    with pytest.raises(NotADirectoryError):
        validate_source(source)


def test_validate_destination_rejects_inside_source(tmp_path):
    source = tmp_path / "source"
    source.mkdir()

    destination = source / "backups"

    with pytest.raises(ValueError):
        validate_destination(source.resolve(), destination)


def test_scan_files_counts_files_and_size(tmp_path):
    source = tmp_path / "source"
    source.mkdir()

    (source / "first.txt").write_text("hello")
    (source / "second.txt").write_text("world!")

    file_count, total_size = scan_files(source)

    assert file_count == 2
    assert total_size == 11


def test_create_backup_success(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "backups"

    source.mkdir()
    (source / "hello.txt").write_text("Hello backup")

    result = create_backup(source, destination)

    archive_path = Path(result["archive"])

    assert result["status"] == "SUCCESS"
    assert result["file_count"] == 1
    assert archive_path.exists()
    assert archive_path.name.endswith(".tar.gz")

    with tarfile.open(archive_path, "r:gz") as archive:
        members = archive.getnames()

    assert "source/hello.txt" in members


def test_create_backup_empty_source(tmp_path):
    source = tmp_path / "empty"
    destination = tmp_path / "backups"

    source.mkdir()

    result = create_backup(source, destination)

    assert result["status"] == "SUCCESS"
    assert result["file_count"] == 0
    assert Path(result["archive"]).exists()
