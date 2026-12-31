# scripts/start_brain.ps1 — Portable localhost launcher for JARVIS Core FastAPI server.
# Writes PID to $DataDir\jarvis_core.pid so scripts/stop_brain.ps1 can stop ONLY this instance.

[CmdletBinding()]
param(
    [int]$Port = 8788,
    [string]$BindHost = "127.0.0.1",
    [string]$DataDir = "",
    [switch]$RegisterLocalDevice
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

if (-not $DataDir) {
    $DataDir = Join-Path $RepoRoot "data"
}
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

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
    throw "Non-Store python.exe not found."
}

$env:JARVIS_DATA_DIR = $DataDir
$env:JARVIS_REGISTER_LOCAL = if ($RegisterLocalDevice) { "1" } else { "0" }

$pidFile = Join-Path $DataDir "jarvis_core.pid"
$outLog = Join-Path $DataDir "jarvis_core.out.log"
$errLog = Join-Path $DataDir "jarvis_core.err.log"

$argsList = @(
    "-m", "uvicorn",
    "core.api:get_default_app",
    "--factory",
    "--host", $BindHost,
    "--port", "$Port",
    "--log-level", "warning"
)

$proc = Start-Process -FilePath $pyExe -ArgumentList $argsList -WorkingDirectory $RepoRoot -PassThru -WindowStyle Hidden -RedirectStandardOutput $outLog -RedirectStandardError $errLog
$proc.Id | Set-Content -Path $pidFile -Encoding ascii
Write-Output "STARTED pid=$($proc.Id) url=http://$BindHost`:$Port data_dir=$DataDir"
