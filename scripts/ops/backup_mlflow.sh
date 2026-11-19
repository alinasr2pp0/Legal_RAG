#!/usr/bin/env bash
# =============================================================================
# scripts/ops/backup_mlflow.sh
# Daily backup of mlflow.db → reports/mlflow-backup-<timestamp>.db
# =============================================================================
set -euo pipefail

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || realpath "$(dirname "$0")/../..")"
SRC="${REPO_ROOT}/mlflow.db"
DEST_DIR="${REPO_ROOT}/reports"

if [[ ! -f "$SRC" ]]; then
    echo "⚠️  $SRC not found – nothing to back up."
    exit 0
fi

mkdir -p "$DEST_DIR"
TIMESTAMP=$(date +"%Y%m%d-%H%M%S")
DEST="${DEST_DIR}/mlflow-backup-${TIMESTAMP}.db"
cp "$SRC" "$DEST"
echo "✅  MLflow backup created: $DEST ($(du -h "$DEST" | cut -f1))"

# Keep only the 7 most recent backups
cd "$DEST_DIR"
ls -t mlflow-backup-*.db 2>/dev/null | tail -n +8 | xargs -r rm --
