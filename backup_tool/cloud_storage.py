import os
import tempfile
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError, BotoCoreError


class CloudStorage:
    """Reliable S3-compatible object storage operations."""

    def __init__(
        self,
        endpoint_url=None,
        access_key=None,
        secret_key=None,
        bucket_name=None,
    ):
        self.endpoint_url = endpoint_url or os.getenv(
            "S3_ENDPOINT_URL", "http://localhost:9000"
        )

        self.access_key = access_key or os.getenv("S3_ACCESS_KEY")

        self.secret_key = secret_key or os.getenv("S3_SECRET_KEY")

        self.bucket_name = bucket_name or os.getenv("S3_BUCKET_NAME", "linux-backups")

        if not self.access_key or not self.secret_key:
            raise ValueError(
                "S3 credentials are missing. " "Set S3_ACCESS_KEY and S3_SECRET_KEY."
            )

        self.client = boto3.client(
            "s3",
            endpoint_url=self.endpoint_url,
            aws_access_key_id=self.access_key,
            aws_secret_access_key=self.secret_key,
            region_name=os.getenv("AWS_DEFAULT_REGION", "us-east-1"),
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                connect_timeout=10,
                read_timeout=60,
                retries={
                    "max_attempts": 3,
                    "mode": "standard",
                },
            ),
        )

    def test_connection(self):
        """Check whether the configured bucket is accessible."""
        try:
            self.client.head_bucket(Bucket=self.bucket_name)
            return True

        except (ClientError, BotoCoreError) as error:
            raise RuntimeError(f"Cloud storage connection failed: {error}") from error

    def upload_file(self, local_path, object_name):
        """Upload a local file and verify its remote size."""

        local_path = Path(local_path)

        if not local_path.is_file():
            raise FileNotFoundError(f"Upload source does not exist: {local_path}")

        try:
            local_size = local_path.stat().st_size

            self.client.upload_file(
                str(local_path),
                self.bucket_name,
                object_name,
            )

            response = self.client.head_object(
                Bucket=self.bucket_name,
                Key=object_name,
            )

            remote_size = response["ContentLength"]

            if remote_size != local_size:
                raise RuntimeError(
                    "Upload size mismatch: " f"local={local_size}, remote={remote_size}"
                )

            return object_name

        except (ClientError, BotoCoreError) as error:
            raise RuntimeError(
                f"Cloud upload failed for {object_name}: {error}"
            ) from error

    def download_file(self, object_name, destination):
        """Download safely without overwriting an existing destination."""

        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)

        if destination.exists():
            raise FileExistsError(f"Download destination already exists: {destination}")

        temporary_path = None

        try:
            response = self.client.head_object(
                Bucket=self.bucket_name,
                Key=object_name,
            )

            expected_size = response["ContentLength"]

            fd, temporary_name = tempfile.mkstemp(
                prefix=".cloud_download_",
                dir=destination.parent,
            )

            os.close(fd)
            temporary_path = Path(temporary_name)

            self.client.download_file(
                self.bucket_name,
                object_name,
                str(temporary_path),
            )

            actual_size = temporary_path.stat().st_size

            if actual_size != expected_size:
                raise RuntimeError(
                    "Download size mismatch: "
                    f"expected={expected_size}, actual={actual_size}"
                )

            # Atomic publication without replacing an existing file.
            os.link(temporary_path, destination)
            temporary_path.unlink()

            return destination

        except (ClientError, BotoCoreError) as error:
            raise RuntimeError(
                f"Cloud download failed for {object_name}: {error}"
            ) from error

        finally:
            if temporary_path and temporary_path.exists():
                temporary_path.unlink()

    def list_objects(self, prefix=""):
        """List all objects under a prefix using pagination."""

        paginator = self.client.get_paginator("list_objects_v2")

        objects = []

        try:
            for page in paginator.paginate(
                Bucket=self.bucket_name,
                Prefix=prefix,
            ):
                for item in page.get("Contents", []):
                    objects.append(
                        {
                            "key": item["Key"],
                            "size": item["Size"],
                            "last_modified": item["LastModified"],
                        }
                    )

            return objects

        except (ClientError, BotoCoreError) as error:
            raise RuntimeError(f"Cloud object listing failed: {error}") from error
