# scripts/start_node.ps1 — Launch JARVIS outbound authenticated node (LAPTOP or PC).

[CmdletBinding()]
param(
    [string]$WsUrl = "ws://127.0.0.1:8788/ws/node",
    [string]$DeviceId = "raj-laptop-node",
    [ValidateSet("LAPTOP","PC")][string]$DeviceClass = "LAPTOP",
    [string]$DisplayName = "RAJ Laptop",
    [string]$DataDir = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not $DataDir) { $DataDir = Join-Path $RepoRoot "data" }
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

if (-not $env:JARVIS_CORE_TOKEN) {
    Write-Output "REFUSED: Set JARVIS_CORE_TOKEN in env first."
    exit 2
}

$pyExe = (Get-Command python.exe -ErrorAction SilentlyContinue).Source
if (-not $pyExe -or $pyExe -match "WindowsApps\\python\.exe$") {
    $pyExe = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
}

$pidFile = Join-Path $DataDir "node_$DeviceId.pid"
$outLog = Join-Path $DataDir "node_$DeviceId.out.log"
$errLog = Join-Path $DataDir "node_$DeviceId.err.log"

$argsList = @("devices/node_runtime.py", "--ws-url", $WsUrl, "--device-id", $DeviceId, "--device-class", $DeviceClass, "--display-name", $DisplayName)
$proc = Start-Process -FilePath $pyExe -ArgumentList $argsList -WorkingDirectory $RepoRoot -PassThru -WindowStyle Hidden -RedirectStandardOutput $outLog -RedirectStandardError $errLog
$proc.Id | Set-Content -Path $pidFile -Encoding ascii
Write-Output "STARTED_NODE pid=$($proc.Id) device_id=$DeviceId class=$DeviceClass"
