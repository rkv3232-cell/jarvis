# scripts/doctor.ps1 — Single Portable Diagnostic Entry Point (Read-Only)
# Runs setup_check.ps1 + scripts/health_check.py without installing or changing anything.

[CmdletBinding()]
param(
    [string]$RepoRoot = ""
)

$ErrorActionPreference = "Stop"

if (-not $RepoRoot) {
    $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
}

Write-Output "================ JARVIS DOCTOR ================"
& (Join-Path $PSScriptRoot "setup_check.ps1") -RepoRoot $RepoRoot

$pyExe = $null
$cmd = Get-Command python.exe -ErrorAction SilentlyContinue
if ($cmd -and ($cmd.Source -notmatch "WindowsApps\\python\.exe$")) {
    $pyExe = $cmd.Source
}
if (-not $pyExe) {
    $fallback = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
    if (Test-Path $fallback) { $pyExe = $fallback }
}

if (-not $pyExe) {
    Write-Output "ERROR: Non-Store python.exe not found; skipping health_check.py."
    exit 1
}

Write-Output ""
Write-Output "=== Foundation Health Check (JSON) ==="
& $pyExe (Join-Path $PSScriptRoot "health_check.py")
exit $LASTEXITCODE
