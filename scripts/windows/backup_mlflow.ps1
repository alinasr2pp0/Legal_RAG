# Backup MLflow SQLite DB
# Backs up mlflow.db to reports/ with timestamp.
# Retains only the 7 most recent backups.

[CmdletBinding()]
param()

$repoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$src      = Join-Path $repoRoot "mlflow.db"
$destDir  = Join-Path $repoRoot "reports"

if (-not (Test-Path $src)) {
    Write-Warning "mlflow.db not found at $src - nothing to back up."
    exit 0
}

New-Item -ItemType Directory -Force -Path $destDir | Out-Null
$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$dest = Join-Path $destDir "mlflow-backup-$timestamp.db"
Copy-Item -Path $src -Destination $dest -Force
$fileObj = Get-Item $dest
$sizeKb = [math]::Round($fileObj.Length / 1024, 1)
Write-Host "MLflow backup created: $dest ($sizeKb KB)"

# Keep only the 7 most recent backups
Get-ChildItem -Path $destDir -Filter "mlflow-backup-*.db" |
    Sort-Object Name -Descending |
    Select-Object -Skip 7 |
    Remove-Item -Force
