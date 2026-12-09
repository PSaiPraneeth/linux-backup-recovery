import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from backup_tool import main as cli


def test_cloud_upload_command_success(monkeypatch, capsys):
    mock_upload = MagicMock(
        return_value={
            "backup_id": "test-backup-001",
            "uploaded": [
                "test-backup-001/archive.tar.gz",
                "test-backup-001/archive.sha256",
                "test-backup-001/manifest.json",
            ],
            "files_checked": 4,
            "archive_size": 556,
        }
    )

    monkeypatch.setattr(cli, "upload_backup_to_cloud", mock_upload)
    monkeypatch.setattr(
        "sys.argv",
        [
            "backup_tool",
            "cloud-upload",
            "--archive",
            "archive.tar.gz",
            "--checksum",
            "archive.sha256",
            "--manifest",
            "manifest.json",
        ],
    )

    cli.main()

    output = capsys.readouterr().out

    assert "CLOUD UPLOAD COMPLETED" in output
    assert "Files uploaded: 3" in output
    assert "Files verified: 4" in output
    mock_upload.assert_called_once()


def test_cloud_download_command_success(monkeypatch, tmp_path, capsys):
    destination = tmp_path / "downloaded.tar.gz"
    destination.write_bytes(b"backup-data")

    mock_storage = MagicMock()
    mock_storage.download_file.return_value = destination

    monkeypatch.setattr(cli, "CloudStorage", lambda: mock_storage)
    monkeypatch.setattr(
        "sys.argv",
        [
            "backup_tool",
            "cloud-download",
            "--object",
            "backup/archive.tar.gz",
            "--destination",
            str(destination),
        ],
    )

    cli.main()

    output = capsys.readouterr().out

    assert "CLOUD DOWNLOAD COMPLETED" in output
    assert "Downloaded size: 11 bytes" in output
    mock_storage.test_connection.assert_called_once()
    mock_storage.download_file.assert_called_once_with(
        "backup/archive.tar.gz", str(destination)
    )


def test_cloud_list_command_success(monkeypatch, capsys):
    mock_storage = MagicMock()
    mock_storage.list_objects.return_value = [
        {
            "key": "backup/archive.tar.gz",
            "size": 556,
            "last_modified": "2026-12-09",
        }
    ]

    monkeypatch.setattr(cli, "CloudStorage", lambda: mock_storage)
    monkeypatch.setattr(
        "sys.argv",
        ["backup_tool", "cloud-list", "--prefix", "backup/"],
    )

    cli.main()

    output = capsys.readouterr().out

    assert "CLOUD OBJECTS" in output
    assert "Total objects: 1" in output
    assert "backup/archive.tar.gz" in output
    mock_storage.list_objects.assert_called_once_with("backup/")


def test_backup_with_upload_success(monkeypatch, tmp_path, capsys):
    archive = tmp_path / "backup.tar.gz"
    checksum = tmp_path / "backup.tar.gz.sha256"
    manifest = tmp_path / "manifest.json"

    archive.write_bytes(b"backup")
    checksum.write_text("checksum")
    manifest.write_text("{}")

    monkeypatch.setattr(
        cli,
        "create_backup",
        lambda source, destination: {
            "backup_id": "test-backup-002",
            "archive": archive,
            "file_count": 4,
        },
    )

    monkeypatch.setattr(
        cli,
        "create_checksum",
        lambda archive, destination: {
            "checksum": "a" * 64,
            "checksum_file": checksum,
        },
    )

    monkeypatch.setattr(
        cli,
        "create_manifest",
        lambda *args: manifest,
    )

    mock_upload = MagicMock(
        return_value={
            "backup_id": "test-backup-002",
            "uploaded": ["archive", "checksum", "manifest"],
            "files_checked": 4,
            "archive_size": 6,
        }
    )

    monkeypatch.setattr(cli, "upload_backup_to_cloud", mock_upload)
    monkeypatch.setattr(
        "sys.argv",
        ["backup_tool", "backup", "--source", "sample_data", "--upload"],
    )

    cli.main()

    output = capsys.readouterr().out

    assert "BACKUP COMPLETED" in output
    assert "CLOUD UPLOAD COMPLETED" in output
    mock_upload.assert_called_once()

    assert archive.exists()
    assert checksum.exists()
    assert manifest.exists()


def test_backup_upload_failure_preserves_local_files(monkeypatch, tmp_path, capsys):
    archive = tmp_path / "backup.tar.gz"
    checksum = tmp_path / "backup.tar.gz.sha256"
    manifest = tmp_path / "manifest.json"

    archive.write_bytes(b"backup")
    checksum.write_text("checksum")
    manifest.write_text("{}")

    monkeypatch.setattr(
        cli,
        "create_backup",
        lambda source, destination: {
            "backup_id": "test-backup-003",
            "archive": archive,
            "file_count": 4,
        },
    )

    monkeypatch.setattr(
        cli,
        "create_checksum",
        lambda archive, destination: {
            "checksum": "a" * 64,
            "checksum_file": checksum,
        },
    )

    monkeypatch.setattr(
        cli,
        "create_manifest",
        lambda *args: manifest,
    )

    monkeypatch.setattr(
        cli,
        "upload_backup_to_cloud",
        MagicMock(side_effect=RuntimeError("Cloud unavailable")),
    )

    monkeypatch.setattr(
        "sys.argv",
        ["backup_tool", "backup", "--source", "sample_data", "--upload"],
    )

    with pytest.raises(SystemExit) as error:
        cli.main()

    output = capsys.readouterr()

    assert error.value.code == 1
    assert "LOCAL BACKUP SUCCEEDED" in output.err
    assert "Cloud unavailable" in output.err

    assert archive.exists()
    assert checksum.exists()
    assert manifest.exists()
