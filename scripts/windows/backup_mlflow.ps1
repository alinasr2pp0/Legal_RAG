# Backup MLflow SQLite DB
# يُنسخ mlflow.db إلى مجلد reports/ مع طابع زمني.
# يمكن جدولة هذا الملف عبر Windows Task Scheduler أو cron.

[CmdletBinding()]
param()

$repoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$src      = Join-Path $repoRoot "mlflow.db"
$destDir  = Join-Path $repoRoot "reports"

if (-not (Test-Path $src)) {
    Write-Warning "mlflow.db not found at $src – nothing to back up."
    exit 0
}

New-Item -ItemType Directory -Force -Path $destDir | Out-Null
$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$dest = Join-Path $destDir "mlflow-backup-$timestamp.db"
Copy-Item -Path $src -Destination $dest -Force
$size = (Get-Item $dest).Length / 1KB
Write-Host "✅  MLflow backup created: $dest ($([math]::Round($size,1)) KB)"

# Keep only the 7 most recent backups
Get-ChildItem -Path $destDir -Filter "mlflow-backup-*.db" |
    Sort-Object Name -Descending |
    Select-Object -Skip 7 |
    Remove-Item -Force
