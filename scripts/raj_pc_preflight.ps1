<#
.SYNOPSIS
    Read-only RAJ PC preflight readiness tool (JARVIS v1.0.0-rc4).
    Does NOT install software, modify firewalls, alter services, copy DPAPI vaults, or print secrets.
#>
[CmdletBinding()]
param(
    [string]$ProjectPath = "",
    [string]$JsonOut = ""
)

$ErrorActionPreference = "SilentlyContinue"
if ([string]::IsNullOrWhiteSpace($ProjectPath)) {
    $ProjectPath = Split-Path -Parent $PSScriptRoot
}
if ([string]::IsNullOrWhiteSpace($JsonOut)) {
    $JsonOut = Join-Path $HOME ".jarvis\reports\raj_pc_preflight.json"
}

$os = Get-CimInstance Win32_OperatingSystem
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$gpus = @(Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name })
$drives = @(Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Free -ne $null } | ForEach-Object {
    [ordered]@{
        name    = $_.Name
        free_gb = [math]::Round($_.Free / 1GB, 2)
        used_gb = [math]::Round($_.Used / 1GB, 2)
    }
})

function Test-Cli([string]$cmdName) {
    $found = Get-Command $cmdName -ErrorAction SilentlyContinue
    if ($found) { return [ordered]@{ installed = $true; path = $found.Source } }
    return [ordered]@{ installed = $false; path = $null }
}

function Test-Checkout([string]$name) {
    $parent = Split-Path -Parent $ProjectPath
    $p1 = Join-Path $parent $name
    $p2 = Join-Path "E:\raj verma\Raj Projects" $name
    try { if ([System.IO.Directory]::Exists($p1)) { return [ordered]@{ present = $true; path = $p1 } } } catch {}
    try { if ([System.IO.Directory]::Exists($p2)) { return [ordered]@{ present = $true; path = $p2 } } } catch {}
    return [ordered]@{ present = $false; path = $null }
}

$pyExe = $null
$venvPy = Join-Path $ProjectPath ".venv\Scripts\python.exe"
if (Test-Path -LiteralPath $venvPy) {
    $pyExe = $venvPy
} else {
    $pyCmd = Get-Command python -ErrorAction SilentlyContinue
    if ($pyCmd -and $pyCmd.Source -notmatch "WindowsApps") { $pyExe = $pyCmd.Source }
}

$pyVer = $null
$pyPkgs = [ordered]@{}
if ($pyExe) {
    $pyVer = (& $pyExe --version 2>&1 | Out-String).Trim()
    $pkgOut = & $pyExe -c "import importlib.util, json; mods=['fastapi','uvicorn','pydantic','yaml','psutil','httpx','websockets','pytest','pypdf','docx','openpyxl','win32gui','win32crypt','comtypes','playwright','PIL','numpy','cv2','mcp']; print(json.dumps({m: importlib.util.find_spec(m) is not None for m in mods}))" 2>$null
    if ($pkgOut) {
        $parsed = $pkgOut | ConvertFrom-Json
        foreach ($prop in $parsed.PSObject.Properties) { $pyPkgs[$prop.Name] = [bool]$prop.Value }
    }
}

$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
$nodeVer = if ($nodeCmd) { (& $nodeCmd.Source --version 2>&1 | Out-String).Trim() } else { $null }
$gitCmd = Get-Command git -ErrorAction SilentlyContinue
$gitVer = if ($gitCmd) { (& $gitCmd.Source --version 2>&1 | Out-String).Trim() } else { $null }
$gitCommit = $null
if ($gitCmd -and (Test-Path (Join-Path $ProjectPath ".git"))) {
    $gitCommit = (& $gitCmd.Source -C $ProjectPath rev-parse HEAD 2>$null | Out-String).Trim()
}

$desktopDistOk = Test-Path -LiteralPath (Join-Path $ProjectPath "desktop\dist\index.html")
$electronExeOk = Test-Path -LiteralPath (Join-Path $ProjectPath "desktop\node_modules\electron\dist\electron.exe")
$reqManifestOk = Test-Path -LiteralPath (Join-Path $ProjectPath "requirements.txt")
$notepadPkg = Get-AppxPackage Microsoft.WindowsNotepad -ErrorAction SilentlyContinue
$calcPkg = Get-AppxPackage Microsoft.WindowsCalculator -ErrorAction SilentlyContinue
$pwCacheDir = Join-Path $env:LOCALAPPDATA "ms-playwright"
$pwChromiumOk = (Test-Path -LiteralPath $pwCacheDir) -and (@(Get-ChildItem -LiteralPath $pwCacheDir -Directory -Filter "chromium*" -ErrorAction SilentlyContinue).Count -gt 0)

$providers = [ordered]@{}
foreach ($pair in @(
    @{ Name = "openrouter"; Key = "OPENROUTER_API_KEY" },
    @{ Name = "groq"; Key = "GROQ_API_KEY" },
    @{ Name = "gemini"; Key = "GEMINI_API_KEY" }
)) {
    $kSet = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable($pair.Key))
    $providers[$pair.Name] = [ordered]@{ env_key_present = $kSet }
}

$dpapiVaultPresent = Test-Path -LiteralPath (Join-Path $ProjectPath "data\provider_secrets.dpapi")

$report = [ordered]@{
    schema_version    = "1.0.0-rc4"
    generated_at_utc  = (Get-Date).ToUniversalTime().ToString("o")
    read_only         = $true
    project_path      = $ProjectPath
    git_commit        = $gitCommit
    windows           = [ordered]@{
        caption = $os.Caption
        version = $os.Version
        build   = $os.BuildNumber
    }
    hardware          = [ordered]@{
        cpu_name = $cpu.Name
        cores    = $cpu.NumberOfCores
        logical  = $cpu.NumberOfLogicalProcessors
        ram_gb   = [math]::Round($os.TotalVisibleMemorySize / 1MB, 2)
        gpus     = $gpus
        drives   = $drives
    }
    toolchains        = [ordered]@{
        python_exe = $pyExe
        python     = $pyVer
        node       = $nodeVer
        git        = $gitVer
        docker     = (Test-Cli "docker")
        tailscale  = (Test-Cli "tailscale")
    }
    manifests         = [ordered]@{
        requirements_txt = $reqManifestOk
        desktop_dist     = $desktopDistOk
        electron_binary  = $electronExeOk
        playwright_cache = $pwChromiumOk
    }
    windows_apps      = [ordered]@{
        notepad_installed    = [bool]$notepadPkg
        notepad_version      = if ($notepadPkg) { $notepadPkg.Version } else { $null }
        calculator_installed = [bool]$calcPkg
        calculator_version   = if ($calcPkg) { $calcPkg.Version } else { $null }
    }
    external_checkouts = [ordered]@{
        hermes   = (Test-Checkout "hermes-agent")
        openclaw = (Test-Checkout "openclaw")
        noca     = (Test-Checkout "NOCA")
        nemoclaw = (Test-Checkout "NemoClaw")
        opensky  = (Test-Checkout "opensky")
    }
    python_packages   = $pyPkgs
    windows_uia_com   = ([bool]$pyPkgs["comtypes"] -and [bool]$pyPkgs["win32gui"])
    dpapi_vault_local = $dpapiVaultPresent
    providers_env     = $providers
    core_auth_present = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable("JARVIS_CORE_TOKEN"))
    telegram_optin    = ([Environment]::GetEnvironmentVariable("JARVIS_ENABLE_TELEGRAM_POLLING") -eq "1")
    secrets_printed   = $false
}

$outDir = Split-Path -Parent $JsonOut
if ($outDir -and -not (Test-Path $outDir)) {
    New-Item -ItemType Directory -Path $outDir -Force | Out-Null
}
$report | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $JsonOut -Encoding UTF8

Write-Host "=== JARVIS v1.0.0-rc4 RAJ PC Preflight (READ-ONLY) ===" -ForegroundColor Cyan
Write-Host ("OS      : {0} ({1})" -f $report.windows.caption, $report.windows.version)
Write-Host ("CPU/RAM : {0} | {1} GB RAM" -f $report.hardware.cpu_name, $report.hardware.ram_gb)
Write-Host ("Drives  : {0}" -f (($report.hardware.drives | ForEach-Object { "$($_.name): $($_.free_gb) GB free" }) -join " | "))
Write-Host ("Tools   : Python={0} | Node={1} | Git={2} | Tailscale={3}" -f $pyVer, $nodeVer, $gitVer, $report.toolchains.tailscale.installed)
Write-Host ("Commit  : {0}" -f $gitCommit)
Write-Host ("Desktop : dist={0} | electron={1} | playwright_cache={2}" -f $desktopDistOk, $electronExeOk, $pwChromiumOk)
Write-Host ("Apps    : Notepad={0} ({1}) | Calculator={2} ({3})" -f $report.windows_apps.notepad_installed, $report.windows_apps.notepad_version, $report.windows_apps.calculator_installed, $report.windows_apps.calculator_version)
Write-Host ("WinUIA  : {0} | DPAPI_local={1} (NEVER copy Laptop vault!)" -f $report.windows_uia_com, $dpapiVaultPresent)
Write-Host ("Agents  : Hermes={0} | OpenClaw={1} | NOCA={2} | NemoClaw={3} | OpenSky={4}" -f $report.external_checkouts.hermes.present, $report.external_checkouts.openclaw.present, $report.external_checkouts.noca.present, $report.external_checkouts.nemoclaw.present, $report.external_checkouts.opensky.present)
Write-Host ("Report  : {0} (zero secrets printed)" -f $JsonOut) -ForegroundColor Green
