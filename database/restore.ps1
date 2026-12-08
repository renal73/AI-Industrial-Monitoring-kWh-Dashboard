# Restore a pg_dump file into a NEW database.
#
# The dashboard never restores automatically (ARCH §14.3): overwriting the live
# `power_monitoring` database would destroy data the acquisition script is still
# writing to. This script always targets a separate database so the operator can
# inspect the restored copy before switching anything over.
#
# Usage:
#   .\database\restore.ps1 -Dump 'E:\PowerMeterBackups\power_monitoring_full_....dump'
#   .\database\restore.ps1 -Dump ... -Target power_monitoring_restore2
param(
    [Parameter(Mandatory = $true)][string]$Dump,
    [string]$Target = "power_monitoring_restore",
    [string]$PgBin = "C:\Program Files\PostgreSQL\18\bin",
    [string]$DbHost = "localhost",
    [int]$Port = 5433,
    [string]$User = "postgres"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $Dump)) { throw "Dump not found: $Dump" }
$pgRestore = Join-Path $PgBin "pg_restore.exe"
$createdb = Join-Path $PgBin "createdb.exe"
if (-not (Test-Path -LiteralPath $pgRestore)) { throw "pg_restore not found in $PgBin" }

$secure = Read-Host "Password for PostgreSQL user '$User'" -AsSecureString
$env:PGPASSWORD = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
)

Write-Host "Creating database $Target on $DbHost`:$Port ..."
& $createdb -h $DbHost -p $Port -U $User $Target

Write-Host "Restoring $Dump into $Target ..."
& $pgRestore -h $DbHost -p $Port -U $User -d $Target --no-owner --exit-on-error $Dump

Write-Host ""
Write-Host "Done. Verify with:"
Write-Host "  psql -h $DbHost -p $Port -U $User -d $Target -c `"select count(*) from power_meter`""
Write-Host ""
Write-Host "The live database was NOT touched. Switch over deliberately after checking the copy."
