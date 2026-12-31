# scripts/stop_brain.ps1 — Safely stop ONLY the JARVIS Core instance recorded in jarvis_core.pid.

[CmdletBinding()]
param(
    [string]$DataDir = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not $DataDir) {
    $DataDir = Join-Path $RepoRoot "data"
}

$pidFile = Join-Path $DataDir "jarvis_core.pid"
if (-not (Test-Path $pidFile)) {
    Write-Output "NO_PID_FILE: $pidFile"
    exit 0
}

$targetPid = (Get-Content $pidFile -Raw).Trim()
if ($targetPid -match '^\d+$') {
    $proc = Get-Process -Id ([int]$targetPid) -ErrorAction SilentlyContinue
    if ($proc) {
        Stop-Process -Id ([int]$targetPid) -Force
        Write-Output "STOPPED pid=$targetPid"
    } else {
        Write-Output "ALREADY_STOPPED pid=$targetPid"
    }
}
Remove-Item -Path $pidFile -Force -ErrorAction SilentlyContinue
