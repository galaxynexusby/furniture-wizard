<#
.SYNOPSIS
  Registers or removes a Windows Task Scheduler job that runs tools\sync_all.ps1 automatically.

.DESCRIPTION
  Runs under the current Windows user (no administrator elevation required) at logon and daily at 09:30,
  logging output to %LOCALAPPDATA%\FurnitureWizard\sync.log.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\tools\register_sync_task.ps1

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\tools\register_sync_task.ps1 -Unregister
#>
[CmdletBinding()]
param(
  [string]$TaskName = 'FurnitureWizard_UpstreamSync',
  [string]$DailyAt = '09:30',
  [switch]$Unregister
)

$ErrorActionPreference = 'Stop'

if ($Unregister) {
  if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "[OK] Removed scheduled task '$TaskName'." -ForegroundColor Green
  } else {
    Write-Host "Scheduled task '$TaskName' does not exist." -ForegroundColor Yellow
  }
  return
}

$WorkspaceRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$syncScript = Join-Path $WorkspaceRoot 'tools\sync_all.ps1'
if (-not (Test-Path -LiteralPath $syncScript)) {
  throw "Missing sync script: $syncScript"
}

$logPath = Join-Path $env:LOCALAPPDATA 'FurnitureWizard\sync.log'
New-Item -ItemType Directory -Force -Path (Split-Path $logPath -Parent) | Out-Null

$argList = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$syncScript`" -CheckUpstreams -LogFile `"$logPath`""
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $argList -WorkingDirectory $WorkspaceRoot
$triggers = @(
  (New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME),
  (New-ScheduledTaskTrigger -Daily -At $DailyAt)
)
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $triggers -Settings $settings -Force | Out-Null
Write-Host "[OK] Registered scheduled task '$TaskName' (at logon + daily $DailyAt)." -ForegroundColor Green
Write-Host "Logs will be written to: $logPath" -ForegroundColor Cyan
