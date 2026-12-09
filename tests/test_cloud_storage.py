
from datetime import datetime, timezone
from pathlib import Path

import pytest
from botocore.exceptions import ClientError

from backup_tool.cloud_storage import CloudStorage


class FakePaginator:
    def __init__(self, pages):
        self.pages = pages

    def paginate(self, **kwargs):
        return iter(self.pages)


class FakeS3Client:
    def __init__(self):
        self.objects = {}
        self.expected_size_override = None
        self.download_error = None
        self.head_error = None
        self.pages = []

    def head_object(self, Bucket, Key):
        if self.head_error:
            raise self.head_error

        if Key not in self.objects:
            raise ClientError(
                {"Error": {"Code": "404", "Message": "Not Found"}},
                "HeadObject",
            )

        size = len(self.objects[Key])

        if self.expected_size_override is not None:
            size = self.expected_size_override

        return {"ContentLength": size}

    def upload_file(self, Filename, Bucket, Key):
        self.objects[Key] = Path(Filename).read_bytes()

    def download_file(self, Bucket, Key, Filename):
        if self.download_error:
            raise self.download_error

        Path(Filename).write_bytes(self.objects[Key])

    def get_paginator(self, operation):
        assert operation == "list_objects_v2"
        return FakePaginator(self.pages)


@pytest.fixture
def storage():
    instance = CloudStorage.__new__(CloudStorage)
    instance.bucket_name = "test-bucket"
    instance.client = FakeS3Client()
    return instance


def test_upload_success(storage, tmp_path):
    source = tmp_path / "backup.tar.gz"
    source.write_bytes(b"test backup data")

    result = storage.upload_file(source, "backups/backup.tar.gz")

    assert result == "backups/backup.tar.gz"
    assert storage.client.objects["backups/backup.tar.gz"] == b"test backup data"


def test_upload_missing_file(storage, tmp_path):
    source = tmp_path / "missing.tar.gz"

    with pytest.raises(FileNotFoundError):
        storage.upload_file(source, "missing.tar.gz")


def test_download_success(storage, tmp_path):
    storage.client.objects["backup.tar.gz"] = b"recovery data"

    destination = tmp_path / "restored" / "backup.tar.gz"

    result = storage.download_file("backup.tar.gz", destination)

    assert result == destination
    assert destination.read_bytes() == b"recovery data"
    assert list(destination.parent.glob(".cloud_download_*")) == []


def test_download_refuses_overwrite(storage, tmp_path):
    destination = tmp_path / "existing.txt"
    destination.write_text("original content")

    with pytest.raises(FileExistsError):
        storage.download_file("backup.tar.gz", destination)

    assert destination.read_text() == "original content"


def test_download_missing_object(storage, tmp_path):
    destination = tmp_path / "missing.txt"

    with pytest.raises(RuntimeError, match="Cloud download failed"):
        storage.download_file("nonexistent.txt", destination)

    assert not destination.exists()
    assert list(tmp_path.glob(".cloud_download_*")) == []


def test_download_size_mismatch(storage, tmp_path):
    storage.client.objects["backup.tar.gz"] = b"correct data"
    storage.client.expected_size_override = 999

    destination = tmp_path / "backup.tar.gz"

    with pytest.raises(RuntimeError, match="Download size mismatch"):
        storage.download_file("backup.tar.gz", destination)

    assert not destination.exists()
    assert list(tmp_path.glob(".cloud_download_*")) == []


def test_download_transfer_failure_cleans_temporary_file(storage, tmp_path):
    storage.client.objects["backup.tar.gz"] = b"backup data"
    storage.client.download_error = OSError("Simulated transfer failure")

    destination = tmp_path / "backup.tar.gz"

    with pytest.raises(OSError, match="Simulated transfer failure"):
        storage.download_file("backup.tar.gz", destination)

    assert not destination.exists()
    assert list(tmp_path.glob(".cloud_download_*")) == []


def test_list_objects_across_multiple_pages(storage):
    timestamp = datetime.now(timezone.utc)

    storage.client.pages = [
        {
            "Contents": [
                {
                    "Key": "backup/file1.tar.gz",
                    "Size": 100,
                    "LastModified": timestamp,
                }
            ]
        },
        {
            "Contents": [
                {
                    "Key": "backup/file2.tar.gz",
                    "Size": 200,
                    "LastModified": timestamp,
                }
            ]
        },
    ]

    objects = storage.list_objects(prefix="backup/")

    assert len(objects) == 2
    assert objects[0]["key"] == "backup/file1.tar.gz"
    assert objects[1]["key"] == "backup/file2.tar.gz"
