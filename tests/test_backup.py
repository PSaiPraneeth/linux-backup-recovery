import tarfile
from pathlib import Path

import pytest
import backup_tool.backup as backup_module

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


def test_create_backup_detects_source_modification(tmp_path, monkeypatch):
    source = tmp_path / "source"
    destination = tmp_path / "backups"

    source.mkdir()
    file_path = source / "hello.txt"
    file_path.write_text("Original content")

    original_add = tarfile.TarFile.add
    modified = False

    def add_then_modify(self, name, arcname=None, recursive=True, *, filter=None):
        nonlocal modified

        result = original_add(
            self,
            name,
            arcname=arcname,
            recursive=recursive,
            filter=filter,
        )

        if Path(name) == file_path and not modified:
            file_path.write_text("Modified content during backup")
            modified = True

        return result

    monkeypatch.setattr(tarfile.TarFile, "add", add_then_modify)

    with pytest.raises(RuntimeError, match="Source changed during backup"):
        backup_module.create_backup(source, destination)

    assert modified
    assert list(destination.glob("backup_*.tar.gz")) == []
    assert list(destination.glob(".backup_*.tmp")) == []


def test_create_backup_detects_source_deletion(tmp_path, monkeypatch):
    source = tmp_path / "source"
    destination = tmp_path / "backups"

    source.mkdir()
    file_path = source / "hello.txt"
    file_path.write_text("Original content")

    original_add = tarfile.TarFile.add
    deleted = False

    def add_then_delete(self, name, arcname=None, recursive=True, *, filter=None):
        nonlocal deleted

        result = original_add(
            self,
            name,
            arcname=arcname,
            recursive=recursive,
            filter=filter,
        )

        if Path(name) == file_path and not deleted:
            file_path.unlink()
            deleted = True

        return result

    monkeypatch.setattr(tarfile.TarFile, "add", add_then_delete)

    with pytest.raises(RuntimeError, match="Source changed during backup"):
        backup_module.create_backup(source, destination)

    assert deleted
    assert list(destination.glob("backup_*.tar.gz")) == []
    assert list(destination.glob(".backup_*.tmp")) == []
