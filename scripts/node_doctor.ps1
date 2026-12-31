# scripts/node_doctor.ps1 — Read-only node prerequisite check.

[CmdletBinding()]
param(
    [string]$DeviceId = "raj-laptop-node",
    [string]$DataDir = ""
)

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not $DataDir) { $DataDir = Join-Path $RepoRoot "data" }
$pidFile = Join-Path $DataDir "node_$DeviceId.pid"
$pidAlive = $false
if (Test-Path $pidFile) {
    $tpid = (Get-Content $pidFile -Raw).Trim()
    if ($tpid -match '^\d+$' -and (Get-Process -Id ([int]$tpid) -ErrorAction SilentlyContinue)) {
        $pidAlive = $true
    }
}

Write-Output "=== JARVIS Node Doctor ==="
Write-Output "device_id       : $DeviceId"
Write-Output "token_configured: $([bool]($env:JARVIS_CORE_TOKEN -and $env:JARVIS_CORE_TOKEN.Trim()))"
Write-Output "node_running    : $pidAlive"
