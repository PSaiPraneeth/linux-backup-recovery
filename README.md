# Automated Linux Backup, Recovery and Retention System

A Python-based Linux backup and recovery tool designed to automate file backups, verify archive integrity, restore files safely, and manage backup retention.

## Features

- **Automated backups:** Creates compressed TAR.GZ archives of source directories.
- **SHA-256 integrity checks:** Generates checksums to detect accidental archive corruption.
- **Backup verification:** Validates checksums and archive contents before restoration.
- **Safe restoration:** Rejects unsafe archive paths and symbolic links, refuses to overwrite existing destinations, and extracts into a temporary directory before publishing restored files.
- **Retention management:** Keeps a configurable number of recent valid backups.
- **Quarantine-based deletion:** Moves expired backup files into temporary quarantine before cleanup, with rollback attempts if a move fails.
- **Scheduled execution:** Supports automated execution through Linux cron.
- **Automated tests:** Uses pytest to test backup, verification, restoration, and retention behavior.

## Project Structure

```text
linux-backup-recovery/
├── backup_tool/
│   ├── backup.py
│   ├── checksum.py
│   ├── config.py
│   ├── main.py
│   ├── manifest.py
│   ├── restore.py
│   ├── retention.py
│   └── verify.py
├── config/
│   └── backup_config.json
├── sample_data/
├── scripts/
│   └── run_backup.sh
├── tests/
├── backups/
├── logs/
├── reports/
├── restored/
├── requirements.txt
└── README.md
```

## Requirements

- Linux or Ubuntu
- Python 3
- pytest for running tests

## Setup

Clone the repository and enter the project directory:

```bash
git clone https://github.com/PSaiPraneeth/linux-backup-recovery.git
cd linux-backup-recovery
```

Create and activate a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
```

Install dependencies after they are listed in `requirements.txt`:

```bash
pip install -r requirements.txt
```

## Testing

Run the complete test suite from the project root:

```bash
python -m pytest -v
```

The current development test suite contains 28 passing tests.

## Operational Notes

- The default retention policy keeps five valid backups.
- Retention runs in dry-run mode by default.
- Archive checksums detect accidental corruption but do not protect against an attacker who can modify both the archive and its checksum.
- Quarantine rollback handles ordinary move failures, but it is not a fully crash-proof transaction.
- The current backup destination is local storage. It is not yet an off-site disaster recovery solution.

## Future Improvements

- Remote backup storage using Amazon S3.
- Encryption at rest.
- Concurrent execution locking.
- Stronger protection against files changing during backup and restore.
- Monitoring, alerting, and backup health reporting.
- Integration and failure-injection testing.

## Project Status

Learning and portfolio project under active development. Not intended for production deployment without further security, reliability, and disaster recovery hardening.