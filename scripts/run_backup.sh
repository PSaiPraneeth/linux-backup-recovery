#!/bin/bash

set -Eeuo pipefail

PROJECT_DIR="$HOME/linux-backup-recovery"
PYTHON="$PROJECT_DIR/venv/bin/python"

cd "$PROJECT_DIR"

"$PYTHON" -m backup_tool.main backup \
    --source "$PROJECT_DIR/sample_data" \
    --destination "$PROJECT_DIR/backups/archives"

"$PYTHON" -m backup_tool.main retention --keep 5
