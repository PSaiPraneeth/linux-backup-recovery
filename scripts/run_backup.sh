#!/bin/bash

set -Eeuo pipefail

PROJECT_DIR="$HOME/linux-backup-recovery"
PYTHON="$PROJECT_DIR/venv/bin/python"
LOCK_FILE="$PROJECT_DIR/backup.lock"

# Prevent simultaneous backup executions
exec 200>"$LOCK_FILE"

if ! flock -n 200; then
    echo "Another backup process is already running. Exiting."
    exit 1
fi

cd "$PROJECT_DIR"

echo "Backup process started."

"$PYTHON" -m backup_tool.main backup \
    --source "$PROJECT_DIR/sample_data" \
    --destination "$PROJECT_DIR/backups/archives"

"$PYTHON" -m backup_tool.main retention --keep 5

echo "Backup process completed."