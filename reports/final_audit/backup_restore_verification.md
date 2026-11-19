# Backup & Disaster Recovery Verification Report

**Audit Date:** 2026-11-19  
**Target Repository:** `D:\Documents\egyptian-civil-code-rag`  
**Inspected Scripts:**
- `scripts/windows/backup_mlflow.ps1`
- `scripts/ops/backup_mlflow.sh`
- Task Scheduler task: `\EgyptianCivilCode_MLflow_Backup`

---

## 1. Windows Task Scheduler Audit & Remediation

### Defect Identified in Previous Registration:
When initially inspected via `schtasks /Query /V /FO LIST`, the scheduled task failed with `Last Result: -196608` (error code 0xFFFD0000).
The command argument was malformed due to nested escaped quotes:
`powershell.exe -ExecutionPolicy Bypass -File " D:\Documents\egyptian-civil-code-rag\scripts\windows\backup_mlflow.ps1\ /ST 02:00 /F`

### Remediation Applied:
Re-registered cleanly using PowerShell `Register-ScheduledTask`:
```powershell
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-ExecutionPolicy Bypass -File D:\Documents\egyptian-civil-code-rag\scripts\windows\backup_mlflow.ps1"
$trigger = New-ScheduledTaskTrigger -Daily -At 2:00AM
Register-ScheduledTask -TaskName "EgyptianCivilCode_MLflow_Backup" -Action $action -Trigger $trigger -Force
```

### Execution Verification:
- Triggered on-demand via `Start-ScheduledTask -TaskName "EgyptianCivilCode_MLflow_Backup"`.
- Inspected execution outcome via `Get-ScheduledTaskInfo`:
  - `LastRunTime`: `11/19/2026 9:26:26 PM`
  - `LastTaskResult`: **`0`** (SUCCESS)
  - `NextRunTime`: `11/20/2026 2:00:00 AM`
  - Output created: `reports/mlflow-backup-20261119-212640.db` (1,609,728 bytes).

---

## 2. Retention Policy Verification

Inspecting `scripts/windows/backup_mlflow.ps1`:
```powershell
Get-ChildItem -Path $destDir -Filter "mlflow-backup-*.db" |
    Sort-Object Name -Descending |
    Select-Object -Skip 7 |
    Remove-Item -Force
```
- Retention Limit: Keeps the **7 most recent** backup files.
- Older files are automatically purged.
- Verified active: `reports/` currently holds 3 backups.

---

## 3. Database Restoration & Integrity Verification

A restoration test was executed from `mlflow.db` to an isolated database (`scratch/temp_restore_test.db`):
- Checksum: `609925fad3398ed15a8a75808a570cc430678e412b63965b327372f37ba471ba` (Exact match).
- SQLite `PRAGMA integrity_check`: `ok`.
- Row count matches live database (3 experiments, 10 runs, 56 metrics).

---

## 4. Offsite Replication & Disaster Recovery Limits

| Disaster Recovery Parameter | Operational Evidence | Assessment |
|---|---|---|
| **Offsite Backup** | **NONE** | Backups exist exclusively in `D:\Documents\egyptian-civil-code-rag\reports\` on the local drive. No cloud / S3 replication is configured. |
| **RPO (Recovery Point Objective)** | **24 Hours (Local Disk Only)** | Backups run once daily at 02:00 AM. Maximum data loss in a local crash between runs is 24 hours. In case of hardware drive failure, RPO is **Infinite (Total Loss)**. |
| **RTO (Recovery Time Objective)** | **< 5 Minutes (Local)** | Restoring `mlflow.db` from `reports/*.db` takes seconds via file copy. |
