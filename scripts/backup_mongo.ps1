# -------------------------------
# MongoDB Backup Script (PowerShell)
# Works in VS Code, PowerShell, Task Scheduler
# -------------------------------

# -------- CONFIG --------
$mongoUri = "mongodb://localhost:27017/mydb"

# Full path to mongodump.exe (adjust to your installation)
$mongoDumpPath = "C:\Users\admin\Downloads\mongodb-database-tools-windows-x86_64-100.13.0\mongodb-database-tools-windows-x86_64-100.13.0\bin\mongodump.exe"


# Backup output directory
$backupRoot = "C:\backups"

# Number of days to keep old backups
$daysToKeep = 90

# -------- SCRIPT --------
# Create timestamped folder
$timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
$backupPath = Join-Path $backupRoot "mongo_$timestamp"

Write-Host "Starting MongoDB backup to $backupPath..."

# Ensure backup folder exists
New-Item -ItemType Directory -Path $backupPath -Force | Out-Null

# Run mongodump
if (Test-Path $mongoDumpPath) {
    & $mongoDumpPath --uri="$mongoUri" --out="$backupPath"
    Write-Host "Backup completed successfully at: $backupPath"
} else {
    Write-Host "ERROR: mongodump.exe not found at $mongoDumpPath"
    exit 1
}

# -------- CLEANUP OLD BACKUPS --------
Write-Host "Cleaning up backups older than $daysToKeep days..."
$cutoff = (Get-Date).AddDays(-$daysToKeep)
Get-ChildItem -Path $backupRoot -Directory | Where-Object { $_.CreationTime -lt $cutoff } | ForEach-Object {
    Remove-Item $_.FullName -Recurse -Force
    Write-Host "Deleted old backup: $($_.FullName)"
}

Write-Host "Old backups cleanup done."
Write-Host "Backup script finished."
