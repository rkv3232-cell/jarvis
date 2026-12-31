# scripts/stop_telegram.ps1 — Safely stop ONLY the recorded Telegram receiver PID & release lock.

[CmdletBinding()]
param(
    [string]$DataDir = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not $DataDir) { $DataDir = Join-Path $RepoRoot "data" }

$pidFile = Join-Path $DataDir "telegram_receiver.pid"
$lockFile = Join-Path $DataDir "telegram_receiver.lock"

if (Test-Path $pidFile) {
    $tpid = (Get-Content $pidFile -Raw).Trim()
    if ($tpid -match '^\d+$') {
        $p = Get-Process -Id ([int]$tpid) -ErrorAction SilentlyContinue
        if ($p) {
            Stop-Process -Id ([int]$tpid) -Force
            Write-Output "STOPPED telegram pid=$tpid"
        }
    }
    Remove-Item -Path $pidFile -Force -ErrorAction SilentlyContinue
}
if (Test-Path $lockFile) {
    Remove-Item -Path $lockFile -Force -ErrorAction SilentlyContinue
    Write-Output "LOCK_REMOVED"
}
Write-Output "TELEGRAM_STOP_OK"
