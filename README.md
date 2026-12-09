# Automated Linux Backup, Recovery and Retention System

A Python-based Linux backup and disaster-recovery learning project that automates compressed backups, integrity verification, safe restoration, retention management, and S3-compatible remote storage.

The project combines Linux administration, Python automation, filesystem operations, Docker, and cloud object storage.

## Features

### Local Backup and Recovery
- Create compressed TAR.GZ backups.
- Generate SHA-256 checksums.
- Generate JSON backup manifests.
- Verify archive integrity before recovery.
- Validate archive contents and reject unsafe paths, symbolic links, and special files.
- Restore through temporary extraction and safe publication.
- Refuse to overwrite existing restore destinations.

### Retention and Automation
- Configurable backup retention.
- Dry-run retention by default.
- Quarantine-based deletion with rollback attempts.
- Shell automation using `flock` to prevent overlapping script executions.
- Linux cron scheduling support.
- Structured application logging.

### Cloud Storage
- S3-compatible object storage using boto3.
- Local object-storage testing using SILO.
- Upload archives, checksums, and manifests.
- Validate backup integrity before cloud upload.
- Upload the manifest last as a completion marker.
- Download objects with size verification and overwrite protection.
- List remote objects with prefix filtering.
- Optional cloud upload during backup creation.

## Architecture

```text
Source Directory
      |
      v
Backup Creation
      |
      v
Compressed TAR.GZ Archive
      |
      +------> SHA-256 Checksum
      |
      +------> JSON Manifest
      |
      v
Integrity Verification
      |
      +--------------------+
      |                    |
      v                    v
Local Storage        S3-Compatible Storage
                           |
                           v
                    Remote Recovery
                           |
                           v
                    Integrity Check
                           |
                           v
                    Safe Restoration
```

## Project Structure

```text
linux-backup-recovery/
├── backup_tool/
│   ├── __init__.py
│   ├── main.py
│   ├── backup.py
│   ├── checksum.py
│   ├── verify.py
│   ├── restore.py
│   ├── manifest.py
│   ├── retention.py
│   ├── config.py
│   └── cloud_storage.py
├── config/
│   └── backup_config.json
├── scripts/
│   └── run_backup.sh
├── tests/
│   ├── test_backup.py
│   ├── test_checksum.py
│   ├── test_restore.py
│   ├── test_retention.py
│   ├── test_cloud_storage.py
│   └── test_cli.py
├── sample_data/
├── backups/
├── logs/
├── reports/
├── restored/
├── docker-compose.yml
├── .env.example
├── .gitignore
├── pytest.ini
├── requirements.txt
└── README.md
```

## Requirements

- Ubuntu or another Linux distribution.
- Python 3.
- Docker Engine or Docker Desktop with Docker Compose.
- Git.
- An S3-compatible object-storage service for cloud features.

## Installation

Clone the repository:

```bash
git clone https://github.com/PSaiPraneeth/linux-backup-recovery.git
cd linux-backup-recovery
```

Create and activate a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Cloud Storage Setup

This project uses SILO as a local S3-compatible storage service for development and integration testing. It is not an actual AWS S3 deployment.

Create your environment file:

```bash
cp .env.example .env
chmod 600 .env
nano .env
```

Set your own credentials and configuration:

```env
S3_ACCESS_KEY=your_access_key
S3_SECRET_KEY=your_strong_password
S3_ENDPOINT_URL=http://localhost:9000
S3_BUCKET_NAME=linux-backups
AWS_DEFAULT_REGION=us-east-1
```

Never commit `.env` or expose its credentials.

Start the object-storage service:

```bash
docker compose up -d
```

Check the container:

```bash
docker ps
```

Open the storage console:

```text
http://localhost:9001
```

Create a bucket named `linux-backups` using the console if it does not already exist.

Load the credentials into the application environment:

```bash
set -a
source .env
set +a
```

Test connectivity:

```bash
python -c "from backup_tool.cloud_storage import CloudStorage; print(CloudStorage().test_connection())"
```

Expected result:

```text
True
```

Docker Compose reads `.env` automatically. The Python application requires the variables to be exported into its environment as shown above.

## Usage

Run commands from the project root with the virtual environment activated.

### 1. Create a Backup

```bash
python -m backup_tool.main backup \
    --source sample_data \
    --destination backups/archives
```

The application creates the archive, checksum, and manifest.

### 2. Create a Checksum

```bash
python -m backup_tool.main checksum \
    --archive backups/archives/your_archive.tar.gz
```

### 3. Verify a Backup

```bash
python -m backup_tool.main verify \
    --archive backups/archives/your_archive.tar.gz
```

The checksum defaults to the corresponding file under `backups/checksums/`.

### 4. Restore a Backup

```bash
python -m backup_tool.main restore \
    --archive backups/archives/your_archive.tar.gz \
    --destination restored/recovery
```

The restore operation verifies the archive before extraction and refuses to overwrite an existing destination.

### 5. Manage Retention

Preview retention:

```bash
python -m backup_tool.main retention --keep 5
```

Execute retention:

```bash
python -m backup_tool.main retention --keep 5 --execute
```

### 6. Upload a Backup to Cloud Storage

A backup can be uploaded automatically during creation:

```bash
python -m backup_tool.main backup \
    --source sample_data \
    --destination backups/archives \
    --upload
```

Alternatively, upload an existing backup set:

```bash
python -m backup_tool.main cloud-upload \
    --archive backups/archives/your_archive.tar.gz \
    --checksum backups/checksums/your_archive.tar.gz.sha256 \
    --manifest backups/manifests/your_manifest.json
```

The upload process validates the manifest, checksum, and archive before uploading the three objects.

### 7. List Cloud Objects

```bash
python -m backup_tool.main cloud-list
```

Filter by backup ID:

```bash
python -m backup_tool.main cloud-list --prefix YOUR_BACKUP_ID/
```

### 8. Download a Cloud Object

```bash
python -m backup_tool.main cloud-download \
    --object YOUR_BACKUP_ID/your_archive.tar.gz \
    --destination cloud_recovery/your_archive.tar.gz
```

Download the associated checksum and manifest objects separately before performing a complete recovery.

Verify the downloaded archive and restore it using the local verification and restore commands.

## Automated Scheduling

The project includes a shell script:

```bash
scripts/run_backup.sh
```

It runs a backup and retention operation with an exclusive `flock` lock.

The script uses the project directory under `$HOME/linux-backup-recovery` and the virtual environment at `venv/bin/python`.

It currently performs local backups and retention; it does not automatically upload to cloud storage.

Cron can be configured to execute the script periodically.

## Testing

Run the complete test suite:

```bash
python -m pytest -v
```

The latest verified development test suite contains **43 passing tests**.

Tests cover:
- Backup creation.
- Checksum generation and verification.
- Safe restoration.
- Retention behavior.
- Cloud storage operations.
- CLI command behavior.
- Cloud upload failure handling.

## Security and Reliability Considerations

- `.env` contains private credentials and must never be committed.
- `.env.example` contains placeholders and is safe to publish.
- Local SILO testing does not establish compatibility with every AWS S3 behavior.
- Actual AWS S3 integration has not yet been validated.
- SHA-256 checksums detect accidental corruption but do not prevent malicious modification of both the archive and checksum.
- Local backups on the same physical storage device are not independent disaster recovery.
- Source consistency checks are best-effort, not filesystem snapshots.
- Cloud uploads can leave partial objects if an operation fails. The manifest is uploaded last as a completion marker.
- The shell script uses `flock`, but direct CLI executions do not share that locking mechanism.
- Encryption at rest and production-grade credential management are not currently implemented.
- Retention quarantine and rollback are not fully crash-proof transactions.

## Project Status

An actively developed portfolio project demonstrating Python automation, Linux administration, backup integrity, recovery workflows, Docker, testing, and S3-compatible object storage.

It is not yet a production-hardened backup platform.
