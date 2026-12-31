<#
.SYNOPSIS
    Single-entry launcher for J.A.R.V.I.S 08 Desktop + compatible local Brain (v0.6.0).
    - Reuses an existing compatible backend if already listening on -Port (zero duplicate services).
    - Never registers Windows startup tasks or prints credentials.
#>
[CmdletBinding()]
param(
    [int]$Port = 8788,
    [switch]$QaMode,
    [switch]$SkipBrainStart,
    [string]$DataDir = ""
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
$desktopDir = Join-Path $repoRoot "desktop"
$brainUrl = "http://127.0.0.1:$Port"

if (-not (Test-Path -LiteralPath (Join-Path $desktopDir "dist\index.html"))) {
    throw "desktop/dist/index.html missing. Run 'npm run build' inside desktop/ first."
}

$electronCandidates = @(
    $env:JARVIS_ELECTRON_EXE,
    (Join-Path $desktopDir "node_modules\electron\dist\electron.exe"),
    "D:\AI-Assistant-App\node_modules\electron\dist\electron.exe"
) | Where-Object {
    $_ -and (Test-Path -LiteralPath $_) -and (Test-Path -LiteralPath (Join-Path (Split-Path -Parent $_) "resources.pak"))
}
$electronCandidates = @($electronCandidates)

if ($electronCandidates.Count -eq 0) {
    throw "Electron executable not found. Set JARVIS_ELECTRON_EXE or install electron in desktop/."
}
$electronExe = $electronCandidates[0]

# Detect existing compatible backend first (avoid duplicate service)
$brainReady = $false
try {
    $resp = Invoke-RestMethod -Uri "$brainUrl/health" -Method Get -TimeoutSec 2
    if ($resp.ok -eq $true -and $resp.service -eq "jarvis-core") {
        $brainReady = $true
        Write-Host "[REUSE] Existing JARVIS Core v$($resp.version) detected at $brainUrl" -ForegroundColor Green
    }
} catch {
    $brainReady = $false
}

if (-not $brainReady -and -not $SkipBrainStart) {
    if ([string]::IsNullOrWhiteSpace($env:JARVIS_CORE_TOKEN)) {
        # Generate an ephemeral session-only random token for local dev launch
        $bytes = New-Object byte[] 24
        [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
        $env:JARVIS_CORE_TOKEN = [Convert]::ToBase64String($bytes)
        Write-Host "[AUTH] Ephemeral local session token created (not logged or persisted)." -ForegroundColor Yellow
    }
    $startBrain = Join-Path $PSScriptRoot "start_brain.ps1"
    $argsList = @("-Port", "$Port", "-RegisterLocalDevice")
    if (-not [string]::IsNullOrWhiteSpace($DataDir)) {
        $env:JARVIS_DATA_DIR = $DataDir
    }
    & $startBrain @argsList
    Start-Sleep -Seconds 2
    try {
        $chk = Invoke-RestMethod -Uri "$brainUrl/health" -Method Get -TimeoutSec 3
        $brainReady = ($chk.ok -eq $true)
    } catch {
        $brainReady = $false
    }
}

Write-Host "[LAUNCH] Starting J.A.R.V.I.S 08 Desktop ($electronExe)..." -ForegroundColor Cyan
$env:JARVIS_BRAIN_URL = $brainUrl
if ($QaMode) { $env:JARVIS_QA_MODE = "1" } else { Remove-Item Env:JARVIS_QA_MODE -ErrorAction SilentlyContinue }

$pidFile = Join-Path $repoRoot "data\desktop.pid"
New-Item -ItemType Directory -Path (Split-Path -Parent $pidFile) -Force | Out-Null
$proc = Start-Process -FilePath $electronExe -ArgumentList "`"$desktopDir`"" -WorkingDirectory $desktopDir -PassThru
$proc.Id | Set-Content -LiteralPath $pidFile -Encoding ASCII
Write-Host "[STARTED] Desktop PID=$($proc.Id) | BackendReady=$brainReady" -ForegroundColor Green
