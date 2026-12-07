
import os
import shutil
import tarfile
import tempfile

from pathlib import Path, PurePosixPath

from backup_tool.verify import verify_backup


def validate_archive_members(archive):
    """Reject unsafe paths, links, and special files before extraction."""
    members = []

    for member in archive:
        member_path = PurePosixPath(member.name)

        if (
            not member.name
            or member_path.is_absolute()
            or ".." in member_path.parts
            or not member_path.parts
        ):
            raise ValueError(f"Unsafe archive path: {member.name}")

        if not (member.isdir() or member.isfile()):
            raise ValueError(
                f"Unsupported archive entry: {member.name}"
            )

        members.append((member, member_path))

    return members


def restore_backup(archive_path, checksum_path, destination):
    archive_path = Path(archive_path).resolve()
    checksum_path = Path(checksum_path).resolve()
    destination = Path(destination).expanduser().resolve()

    # Never overwrite an existing destination.
    if destination.exists():
        raise FileExistsError(
            f"Restore destination already exists: {destination}"
        )

    if not archive_path.is_file():
        raise FileNotFoundError(f"Archive not found: {archive_path}")

    if not checksum_path.is_file():
        raise FileNotFoundError(f"Checksum not found: {checksum_path}")

    # Verify before extracting anything.
    verification = verify_backup(archive_path, checksum_path)

    destination.parent.mkdir(parents=True, exist_ok=True)

    temporary_directory = Path(
        tempfile.mkdtemp(
            prefix=".restore_",
            dir=destination.parent
        )
    )

    try:
        with tarfile.open(archive_path, "r:gz") as archive:
            members = validate_archive_members(archive)

            for member, member_path in members:
                output_path = temporary_directory.joinpath(
                    *member_path.parts
                )

                # Confirm the resolved path stays inside the temp folder.
                if not output_path.resolve().is_relative_to(
                    temporary_directory.resolve()
                ):
                    raise ValueError(
                        f"Path escapes restore directory: {member.name}"
                    )

                if member.isdir():
                    output_path.mkdir(parents=True, exist_ok=True)

                else:
                    output_path.parent.mkdir(
                        parents=True, exist_ok=True
                    )

                    source_file = archive.extractfile(member)

                    if source_file is None:
                        raise ValueError(
                            f"Cannot read archive member: {member.name}"
                        )

                    # Exclusive creation prevents overwriting duplicate paths.
                    with source_file, output_path.open("xb") as target_file:
                        shutil.copyfileobj(
                            source_file, target_file,
                            length=1024 * 1024
                        )

        # Publish only after extraction completes.
        os.rename(temporary_directory, destination)

        return {
            "status": "RESTORED",
            "destination": str(destination),
            "files_restored": verification["files_checked"]
        }

    except Exception:
        if temporary_directory.exists():
            shutil.rmtree(temporary_directory)
        raise
