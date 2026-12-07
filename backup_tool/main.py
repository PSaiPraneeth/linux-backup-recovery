
import argparse
import logging
import sys
from pathlib import Path

from backup_tool.backup import create_backup
from backup_tool.checksum import create_checksum
from backup_tool.verify import verify_backup
from backup_tool.manifest import create_manifest
from backup_tool.config import setup_logging
from backup_tool.restore import restore_backup
from backup_tool.retention import apply_retention

def main():
    logger = setup_logging()

    parser = argparse.ArgumentParser(
        description="Linux Automated Backup System"
    )
    commands = parser.add_subparsers(dest="command", required=True)

    backup_parser = commands.add_parser("backup")
    backup_parser.add_argument("--source", required=True)
    backup_parser.add_argument(
        "--destination", default="backups/archives"
    )

    checksum_parser = commands.add_parser("checksum")
    checksum_parser.add_argument("--archive", required=True)
    checksum_parser.add_argument(
        "--destination", default="backups/checksums"
    )

    verify_parser = commands.add_parser("verify")
    verify_parser.add_argument("--archive", required=True)
    verify_parser.add_argument("--checksum")
    restore_parser = commands.add_parser("restore")
    restore_parser.add_argument("--archive", required=True)
    restore_parser.add_argument("--checksum")
    restore_parser.add_argument("--destination", required=True)
    retention_parser = commands.add_parser("retention")
    retention_parser.add_argument("--keep", type=int, default=5)
    retention_parser.add_argument(
        "--execute",
        action="store_true",
        help="Actually delete expired backups"
    )

    args = parser.parse_args()

    try:
        if args.command == "backup":
            logger.info("Backup started: %s", args.source)

            backup_result = create_backup(
                args.source, args.destination
            )

            checksum_result = create_checksum(
                backup_result["archive"], "backups/checksums"
            )

            manifest_path = create_manifest(
                backup_result,
                checksum_result,
                args.source,
                "backups/manifests"
            )

            logger.info(
                "Backup completed: %s",
                backup_result["backup_id"]
            )

            print("\nBACKUP COMPLETED")
            print(f"Archive: {backup_result['archive']}")
            print(f"Files: {backup_result['file_count']}")
            print(f"Checksum: {checksum_result['checksum']}")
            print(f"Manifest: {manifest_path}")

        elif args.command == "checksum":
            result = create_checksum(
                args.archive, args.destination
            )
            logger.info("Checksum created: %s", args.archive)
            print(f"SHA-256: {result['checksum']}")
            print(f"File: {result['checksum_file']}")

        elif args.command == "verify":
            archive = Path(args.archive)
            checksum = args.checksum or str(
                Path("backups/checksums")
                / f"{archive.name}.sha256"
            )

            result = verify_backup(archive, checksum)
            logger.info("Verification successful: %s", archive)

            print("BACKUP VERIFICATION SUCCESSFUL")
            print(f"Status: {result['status']}")
            print(f"Files checked: {result['files_checked']}")
        elif args.command == "restore":
            archive = Path(args.archive)

            checksum = args.checksum or str(
                Path("backups/checksums")
                / f"{archive.name}.sha256"
            )

            logger.info("Restore started: %s", archive)

            result = restore_backup(
                archive,
                checksum,
                args.destination
            )

            logger.info(
                "Restore completed: %s",
                result["destination"]
            )

            print("RESTORE COMPLETED")
            print(f"Status: {result['status']}")
            print(f"Destination: {result['destination']}")
            print(f"Files restored: {result['files_restored']}")
        elif args.command == "retention":
            apply_retention(
                keep=args.keep,
                dry_run=not args.execute
            )

    except Exception as error:
        logger.exception("Operation failed")
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
