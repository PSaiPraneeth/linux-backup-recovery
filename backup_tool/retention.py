import json
import logging
import shutil
import tempfile
from pathlib import Path

from backup_tool.verify import verify_backup

logger = logging.getLogger("backup_system")


def find_valid_backups(archive_directory, manifest_directory, checksum_directory):
    archive_directory = Path(archive_directory)
    manifest_directory = Path(manifest_directory)
    checksum_directory = Path(checksum_directory)

    valid_backups = []

    for manifest_path in manifest_directory.glob("*.json"):
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

            if manifest.get("status") != "SUCCESS":
                continue

            archive_path = Path(manifest["archive"])
            checksum_path = Path(manifest["checksum_file"])

            if archive_path.parent.resolve() != archive_directory.resolve():
                continue

            if checksum_path.parent.resolve() != checksum_directory.resolve():
                continue

            if not archive_path.is_file() or not checksum_path.is_file():
                continue

            verify_backup(archive_path, checksum_path)

            valid_backups.append(
                {
                    "backup_id": manifest["backup_id"],
                    "manifest": manifest_path,
                    "archive": archive_path,
                    "checksum": checksum_path,
                    "timestamp": manifest["backup_id"],
                }
            )

        except Exception as error:
            logger.warning(
                "Ignoring invalid backup manifest %s: %s", manifest_path, error
            )

    return sorted(valid_backups, key=lambda item: item["timestamp"], reverse=True)


def quarantine_backup(backup):
    """Move all backup files to quarantine, rolling back on failure."""

    paths = (backup["archive"], backup["checksum"], backup["manifest"])

    quarantine_directory = Path(
        tempfile.mkdtemp(prefix=".retention-quarantine-", dir=backup["archive"].parent)
    )

    moved_files = []

    try:
        for index, original_path in enumerate(paths):
            original_path = Path(original_path)
            quarantine_path = quarantine_directory / f"{index}_{original_path.name}"

            shutil.move(str(original_path), str(quarantine_path))

            moved_files.append((quarantine_path, original_path))

    except Exception:
        logger.exception(
            "Quarantine failed for backup %s. Attempting rollback.", backup["backup_id"]
        )

        rollback_errors = []

        for quarantine_path, original_path in reversed(moved_files):
            try:
                shutil.move(str(quarantine_path), str(original_path))
            except Exception as rollback_error:
                rollback_errors.append(rollback_error)
                logger.exception("Rollback failed: %s", original_path)

        if not rollback_errors:
            quarantine_directory.rmdir()
        else:
            logger.critical(
                "Manual recovery required. Quarantine remains at %s",
                quarantine_directory,
            )

        raise RuntimeError(f"Could not quarantine backup {backup['backup_id']}")

    try:
        shutil.rmtree(quarantine_directory)
    except Exception:
        logger.exception(
            "Backup files quarantined but cleanup failed: %s", quarantine_directory
        )
        raise RuntimeError(
            f"Backup {backup['backup_id']} is quarantined; "
            "manual cleanup is required"
        )

    logger.info("Expired backup removed successfully: %s", backup["backup_id"])


def apply_retention(
    archive_directory="backups/archives",
    manifest_directory="backups/manifests",
    checksum_directory="backups/checksums",
    keep=5,
    dry_run=True,
):

    if keep < 1:
        raise ValueError("Retention must keep at least one backup")

    backups = find_valid_backups(
        archive_directory, manifest_directory, checksum_directory
    )

    if not backups:
        raise RuntimeError("No valid backups found. Nothing will be deleted.")

    retained = backups[:keep]
    candidates = backups[keep:]

    print(f"Valid backups found: {len(backups)}")
    print(f"Backups to retain: {len(retained)}")
    print(f"Backups eligible for deletion: {len(candidates)}")

    for backup in candidates:
        print(f"{'WOULD DELETE' if dry_run else 'DELETING'}: " f"{backup['backup_id']}")

    if dry_run:
        print("DRY RUN: No files were deleted.")
        return candidates

    for backup in candidates:
        quarantine_backup(backup)

    print(f"Deleted {len(candidates)} expired backups.")
    return candidates
