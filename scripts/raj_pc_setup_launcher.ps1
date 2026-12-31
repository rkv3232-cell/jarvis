<#
.SYNOPSIS
    Lightweight RAJ PC prerequisite checker & dry-run setup launcher (zero silent installs).
#>
[CmdletBinding()]
param(
    [switch]$DryRun = $true,
    [string]$PreflightJson = ""
)

$ErrorActionPreference = "SilentlyContinue"
if ([string]::IsNullOrWhiteSpace($PreflightJson)) {
    $PreflightJson = Join-Path $HOME ".jarvis\reports\raj_pc_preflight.json"
}

& (Join-Path $PSScriptRoot "raj_pc_preflight.ps1") -JsonOut $PreflightJson
if (-not (Test-Path -LiteralPath $PreflightJson)) {
    Write-Host "Preflight report missing." -ForegroundColor Red
    exit 1
}

$data = Get-Content -Raw -LiteralPath $PreflightJson | ConvertFrom-Json
$missing = @()
if (-not $data.toolchains.python) { $missing += "Python 3.12+" }
if (-not $data.toolchains.node) { $missing += "Node.js 22/24+" }
if (-not $data.toolchains.git) { $missing += "Git" }
if (-not $data.python_packages.fastapi) { $missing += "pip: fastapi" }
if (-not $data.python_packages.httpx) { $missing += "pip: httpx" }
if (-not $data.python_packages.psutil) { $missing += "pip: psutil" }
if (-not $data.core_auth_token_present) { $missing += "env: JARVIS_CORE_TOKEN" }

Write-Host "`n=== Setup Prerequisite Summary ===" -ForegroundColor Cyan
if ($missing.Count -eq 0) {
    Write-Host "All core prerequisites present!" -ForegroundColor Green
} else {
    Write-Host "Missing prerequisites (not auto-installed):" -ForegroundColor Yellow
    foreach ($m in $missing) { Write-Host "  - $m" }
}
if ($DryRun) {
    Write-Host "`n[DRY-RUN] No packages were installed and no services were started." -ForegroundColor Cyan
}
