<#
.SYNOPSIS
    Gracefully stop the JARVIS Desktop instance launched by start_desktop.ps1 (never kills unrelated apps).
#>
[CmdletBinding()]
param()

$repoRoot = Split-Path -Parent $PSScriptRoot
$pidFile = Join-Path $repoRoot "data\desktop.pid"

if (-not (Test-Path -LiteralPath $pidFile)) {
    Write-Host "No desktop.pid file found — nothing to stop." -ForegroundColor Yellow
    exit 0
}

$targetPid = [int]((Get-Content -Raw -LiteralPath $pidFile).Trim())
$proc = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
if ($proc) {
    $null = $proc.CloseMainWindow()
    Start-Sleep -Seconds 1
    if (-not $proc.HasExited) {
        Stop-Process -Id $targetPid -Force -ErrorAction SilentlyContinue
    }
    Write-Host "Stopped JARVIS Desktop PID=$targetPid cleanly." -ForegroundColor Green
} else {
    Write-Host "PID=$targetPid already exited." -ForegroundColor Yellow
}
Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
