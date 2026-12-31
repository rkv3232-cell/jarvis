# scripts/stop_node.ps1 — Safely stop ONLY the recorded node PID.

[CmdletBinding()]
param(
    [string]$DeviceId = "raj-laptop-node",
    [string]$DataDir = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not $DataDir) { $DataDir = Join-Path $RepoRoot "data" }

$pidFile = Join-Path $DataDir "node_$DeviceId.pid"
if (-not (Test-Path $pidFile)) {
    Write-Output "NO_NODE_PID: $pidFile"
    exit 0
}
$tpid = (Get-Content $pidFile -Raw).Trim()
if ($tpid -match '^\d+$') {
    $p = Get-Process -Id ([int]$tpid) -ErrorAction SilentlyContinue
    if ($p) {
        Stop-Process -Id ([int]$tpid) -Force
        Write-Output "STOPPED_NODE pid=$tpid device_id=$DeviceId"
    }
}
Remove-Item -Path $pidFile -Force -ErrorAction SilentlyContinue
