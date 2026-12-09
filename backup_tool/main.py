import argparse
import logging
import sys
from pathlib import Path, PurePosixPath

from backup_tool.backup import create_backup
from backup_tool.checksum import create_checksum
from backup_tool.verify import verify_backup
from backup_tool.manifest import (
    create_manifest,
    validate_manifest,
    verify_manifest_archive,
)
from backup_tool.config import setup_logging
from backup_tool.restore import restore_backup
from backup_tool.retention import apply_retention
from backup_tool.cloud_storage import CloudStorage


def upload_backup_to_cloud(archive, checksum, manifest):
    """Validate and upload a complete backup set to object storage."""

    manifest_data = validate_manifest(manifest)
    backup_id = manifest_data["backup_id"]

    # Prevent unsafe object prefixes.
    if (
        PurePosixPath(backup_id).name != backup_id
        or "/" in backup_id
        or "\\" in backup_id
        or backup_id in {".", ".."}
    ):
        raise ValueError("Invalid backup ID in manifest")

    # Validate archive against both checksum file and manifest.
    verification = verify_backup(archive, checksum)
    manifest_verification = verify_manifest_archive(manifest, archive)

    storage = CloudStorage()
    storage.test_connection()

    prefix = f"{backup_id}/"

    files = [
        (archive, prefix + Path(archive).name),
        (checksum, prefix + Path(checksum).name),
        (manifest, prefix + Path(manifest).name),
    ]

    uploaded = []

    for local_path, object_name in files:
        storage.upload_file(local_path, object_name)
        uploaded.append(object_name)

    return {
        "backup_id": backup_id,
        "uploaded": uploaded,
        "files_checked": verification["files_checked"],
        "archive_size": manifest_verification["archive_size_bytes"],
    }


def main():
    logger = setup_logging()

    parser = argparse.ArgumentParser(description="Linux Automated Backup System")
    commands = parser.add_subparsers(dest="command", required=True)

    backup_parser = commands.add_parser("backup")
    backup_parser.add_argument("--source", required=True)
    backup_parser.add_argument("--destination", default="backups/archives")
    backup_parser.add_argument(
        "--upload",
        action="store_true",
        help="Upload the completed backup to S3-compatible storage",
    )

    checksum_parser = commands.add_parser("checksum")
    checksum_parser.add_argument("--archive", required=True)
    checksum_parser.add_argument("--destination", default="backups/checksums")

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
        "--execute", action="store_true", help="Actually delete expired backups"
    )

    cloud_upload_parser = commands.add_parser("cloud-upload")
    cloud_upload_parser.add_argument("--archive", required=True)
    cloud_upload_parser.add_argument("--checksum", required=True)
    cloud_upload_parser.add_argument("--manifest", required=True)

    cloud_download_parser = commands.add_parser("cloud-download")
    cloud_download_parser.add_argument("--object", required=True)
    cloud_download_parser.add_argument("--destination", required=True)

    cloud_list_parser = commands.add_parser("cloud-list")
    cloud_list_parser.add_argument("--prefix", default="")

    args = parser.parse_args()

    try:
        if args.command == "backup":
            logger.info("Backup started: %s", args.source)

            backup_result = create_backup(args.source, args.destination)

            checksum_result = create_checksum(
                backup_result["archive"], "backups/checksums"
            )

            manifest_path = create_manifest(
                backup_result, checksum_result, args.source, "backups/manifests"
            )

            logger.info("Backup completed: %s", backup_result["backup_id"])

            print("\nBACKUP COMPLETED")
            print(f"Archive: {backup_result['archive']}")
            print(f"Files: {backup_result['file_count']}")
            print(f"Checksum: {checksum_result['checksum']}")
            print(f"Manifest: {manifest_path}")
            if args.upload:
                print("\nStarting cloud upload...")

                try:
                    cloud_result = upload_backup_to_cloud(
                        backup_result["archive"],
                        checksum_result["checksum_file"],
                        manifest_path,
                    )

                    logger.info(
                        "Automatic cloud upload completed: %s",
                        cloud_result["backup_id"],
                    )

                    print("\nCLOUD UPLOAD COMPLETED")
                    print(f"Backup ID: {cloud_result['backup_id']}")
                    print(f"Files uploaded: {len(cloud_result['uploaded'])}")

                    for object_name in cloud_result["uploaded"]:
                        print(f"Object: {object_name}")

                except Exception as cloud_error:
                    logger.exception("Automatic cloud upload failed")
                    print(
                        f"\nLOCAL BACKUP SUCCEEDED, "
                        f"BUT CLOUD UPLOAD FAILED: {cloud_error}",
                        file=sys.stderr,
                    )
                    sys.exit(1)

        elif args.command == "checksum":
            result = create_checksum(args.archive, args.destination)
            logger.info("Checksum created: %s", args.archive)
            print(f"SHA-256: {result['checksum']}")
            print(f"File: {result['checksum_file']}")

        elif args.command == "verify":
            archive = Path(args.archive)
            checksum = args.checksum or str(
                Path("backups/checksums") / f"{archive.name}.sha256"
            )

            result = verify_backup(archive, checksum)
            logger.info("Verification successful: %s", archive)

            print("BACKUP VERIFICATION SUCCESSFUL")
            print(f"Status: {result['status']}")
            print(f"Files checked: {result['files_checked']}")

        elif args.command == "restore":
            archive = Path(args.archive)
            checksum = args.checksum or str(
                Path("backups/checksums") / f"{archive.name}.sha256"
            )

            logger.info("Restore started: %s", archive)

            result = restore_backup(archive, checksum, args.destination)

            logger.info("Restore completed: %s", result["destination"])

            print("RESTORE COMPLETED")
            print(f"Status: {result['status']}")
            print(f"Destination: {result['destination']}")
            print(f"Files restored: {result['files_restored']}")

        elif args.command == "retention":
            apply_retention(keep=args.keep, dry_run=not args.execute)

        elif args.command == "cloud-upload":
            result = upload_backup_to_cloud(args.archive, args.checksum, args.manifest)

            logger.info("Cloud upload completed: %s", result["backup_id"])

            print("\nCLOUD UPLOAD COMPLETED")
            print(f"Backup ID: {result['backup_id']}")
            print(f"Files uploaded: {len(result['uploaded'])}")

            for object_name in result["uploaded"]:
                print(f"Object: {object_name}")

            print(f"Archive size: {result['archive_size']} bytes")
            print(f"Files verified: {result['files_checked']}")

        elif args.command == "cloud-download":
            storage = CloudStorage()
            storage.test_connection()

            destination = storage.download_file(args.object, args.destination)

            logger.info("Cloud download completed: %s", args.object)

            print("\nCLOUD DOWNLOAD COMPLETED")
            print(f"Object: {args.object}")
            print(f"Destination: {destination}")
            print(f"Downloaded size: {destination.stat().st_size} bytes")

        elif args.command == "cloud-list":
            storage = CloudStorage()
            storage.test_connection()

            objects = storage.list_objects(args.prefix)

            print("\nCLOUD OBJECTS")
            print(f"Prefix: {args.prefix or '(all objects)'}")
            print(f"Total objects: {len(objects)}")

            for item in objects:
                print(
                    f"{item['key']} | "
                    f"{item['size']} bytes | "
                    f"{item['last_modified']}"
                )

    except Exception as error:
        logger.exception("Operation failed")
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
