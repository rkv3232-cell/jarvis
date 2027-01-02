<#
.SYNOPSIS
    Lightweight RAJ PC prerequisite checker & dry-run deployment guide (JARVIS v1.0.0-rc4).
    Zero silent installs, zero firewall changes, zero DPAPI copying, zero DB modifications.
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
if (-not $data.toolchains.node) { $missing += "Node.js 20/22/24+" }
if (-not $data.toolchains.git) { $missing += "Git" }
foreach ($req in @("fastapi", "uvicorn", "httpx", "psutil", "websockets", "comtypes", "win32gui", "playwright", "numpy")) {
    if (-not $data.python_packages.$req) { $missing += "pip: $req" }
}
if (-not $data.manifests.desktop_dist) { $missing += "desktop build: npm run build inside desktop/" }
if (-not $data.manifests.electron_binary) { $missing += "electron binary: node node_modules/electron/install.js" }
if (-not $data.manifests.playwright_cache) { $missing += "playwright browser: python -m playwright install chromium" }
if (-not $data.core_auth_present) { $missing += "env: JARVIS_CORE_TOKEN (generate fresh random secret on RAJ PC)" }

Write-Host "`n=== JARVIS v1.0.0-rc4 Deployment Readiness Summary ===" -ForegroundColor Cyan
if ($missing.Count -eq 0) {
    Write-Host "All core v1.0.0-rc4 prerequisites present!" -ForegroundColor Green
} else {
    Write-Host "Missing / manual setup items (NOT auto-installed):" -ForegroundColor Yellow
    foreach ($m in $missing) { Write-Host "  - $m" }
}

Write-Host "`nNext Manual Steps on RAJ PC (read-only guidance):" -ForegroundColor Cyan
Write-Host "  1. Fresh venv   : python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt"
Write-Host "  2. Desktop      : cd desktop; npm ci; node node_modules/electron/install.js; npm run build"
Write-Host "  3. Vault (NEW)  : Configure fresh DPAPI keys via Desktop Settings or scripts/configure_provider.py"
Write-Host "  4. Start Brain  : `$env:JARVIS_DEVICE_ROLE='PC'; .\scripts\start_brain.ps1 -Port 8788 -RegisterLocalDevice"
Write-Host "  5. Start Desk   : .\scripts\start_desktop.ps1"
Write-Host "  6. Rollback     : git checkout 2bfb152 (no DBs modified; stop scripts cleanly terminate only JARVIS PIDs)"
if ($DryRun) {
    Write-Host "`n[DRY-RUN] No packages installed, no firewall changed, no services started." -ForegroundColor Cyan
}
