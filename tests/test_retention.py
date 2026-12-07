import json
import tarfile
from pathlib import Path

import pytest
import shutil
from unittest.mock import patch

from backup_tool.retention import quarantine_backup
from backup_tool.checksum import create_checksum
from backup_tool.retention import (
    find_valid_backups,
    apply_retention,
)


def create_backup_fixture(base, backup_id):
    archive_dir = base / "archives"
    manifest_dir = base / "manifests"
    checksum_dir = base / "checksums"

    archive_dir.mkdir(parents=True, exist_ok=True)
    manifest_dir.mkdir(parents=True, exist_ok=True)

    source = base / f"source_{backup_id}"
    source.mkdir()
    (source / "data.txt").write_text(f"Data {backup_id}")

    archive_path = archive_dir / f"backup_{backup_id}.tar.gz"

    with tarfile.open(archive_path, "w:gz") as archive:
        archive.add(source, arcname=source.name)

    checksum_result = create_checksum(archive_path, checksum_dir)
    checksum_path = Path(checksum_result["checksum_file"])

    manifest = {
        "backup_id": backup_id,
        "status": "SUCCESS",
        "archive": str(archive_path.resolve()),
        "checksum_file": str(checksum_path.resolve()),
    }

    manifest_path = manifest_dir / f"{backup_id}.json"
    manifest_path.write_text(json.dumps(manifest))

    return archive_path, checksum_path, manifest_path


def test_find_valid_backups(tmp_path):
    create_backup_fixture(tmp_path, "20261201T020000Z_aaaa1111")
    create_backup_fixture(tmp_path, "20261202T020000Z_bbbb2222")

    backups = find_valid_backups(
        tmp_path / "archives", tmp_path / "manifests", tmp_path / "checksums"
    )

    assert len(backups) == 2
    assert backups[0]["timestamp"] > backups[1]["timestamp"]


def test_retention_dry_run_does_not_delete(tmp_path):
    files = [
        create_backup_fixture(tmp_path, f"2026120{i}T020000Z_aaaa111{i}")
        for i in range(1, 4)
    ]

    candidates = apply_retention(
        tmp_path / "archives",
        tmp_path / "manifests",
        tmp_path / "checksums",
        keep=2,
        dry_run=True,
    )

    assert len(candidates) == 1

    for path in files[0]:
        assert path.exists()


def test_retention_execute_deletes_old_backup(tmp_path):
    files = [
        create_backup_fixture(tmp_path, f"2026120{i}T020000Z_bbbb111{i}")
        for i in range(1, 4)
    ]

    candidates = apply_retention(
        tmp_path / "archives",
        tmp_path / "manifests",
        tmp_path / "checksums",
        keep=2,
        dry_run=False,
    )

    assert len(candidates) == 1

    for path in files[0]:
        assert not path.exists()

    for path in files[1] + files[2]:
        assert path.exists()


def test_retention_rejects_zero_keep(tmp_path):
    with pytest.raises(ValueError, match="at least one"):
        apply_retention(
            tmp_path / "archives",
            tmp_path / "manifests",
            tmp_path / "checksums",
            keep=0,
        )


def test_retention_refuses_when_no_valid_backups(tmp_path):
    (tmp_path / "archives").mkdir()
    (tmp_path / "manifests").mkdir()
    (tmp_path / "checksums").mkdir()

    with pytest.raises(RuntimeError, match="No valid backups"):
        apply_retention(
            tmp_path / "archives", tmp_path / "manifests", tmp_path / "checksums"
        )


def test_quarantine_rolls_back_when_a_move_fails(tmp_path):
    archive, checksum, manifest = create_backup_fixture(
        tmp_path, "20261204T020000Z_cccc3333"
    )

    backup = {
        "backup_id": "20261204T020000Z_cccc3333",
        "archive": archive,
        "checksum": checksum,
        "manifest": manifest,
    }

    original_move = shutil.move
    move_count = 0

    def failing_move(source, destination, *args, **kwargs):
        nonlocal move_count
        move_count += 1

        if move_count == 2:
            raise OSError("Simulated checksum move failure")

        return original_move(source, destination, *args, **kwargs)

    with patch("backup_tool.retention.shutil.move", side_effect=failing_move):
        with pytest.raises(RuntimeError, match="Could not quarantine"):
            quarantine_backup(backup)

    assert archive.exists()
    assert checksum.exists()
    assert manifest.exists()

    assert not list((tmp_path / "archives").glob(".retention-quarantine-*"))


def test_quarantine_preserves_files_when_cleanup_fails(tmp_path):
    archive, checksum, manifest = create_backup_fixture(
        tmp_path, "20261205T020000Z_dddd4444"
    )

    backup = {
        "backup_id": "20261205T020000Z_dddd4444",
        "archive": archive,
        "checksum": checksum,
        "manifest": manifest,
    }

    with patch(
        "backup_tool.retention.shutil.rmtree",
        side_effect=OSError("Simulated cleanup failure"),
    ):
        with pytest.raises(RuntimeError, match="manual cleanup"):
            quarantine_backup(backup)

    assert not archive.exists()
    assert not checksum.exists()
    assert not manifest.exists()

    quarantine_dirs = list((tmp_path / "archives").glob(".retention-quarantine-*"))

    assert len(quarantine_dirs) == 1

    quarantined_files = list(quarantine_dirs[0].iterdir())
    assert len(quarantined_files) == 3
