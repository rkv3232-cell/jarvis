<#
.SYNOPSIS
    Read-only RAJ PC preflight readiness tool (JARVIS v0.5.1).
    Does NOT install software, modify firewalls, enable WSL, start services, or print secrets.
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

$pyCmd = Get-Command python -ErrorAction SilentlyContinue
$pyVer = $null
$pyPkgs = [ordered]@{}
if ($pyCmd) {
    $pyVer = (& $pyCmd.Source --version 2>&1 | Out-String).Trim()
    $pkgOut = & $pyCmd.Source -c "import importlib.util, json; mods=['fastapi','uvicorn','httpx','psutil','playwright','mcp','pywinauto','comtypes','win32gui','pypdf','docx','openpyxl','yaml','pytest']; print(json.dumps({m: importlib.util.find_spec(m) is not None for m in mods}))" 2>$null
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

$wslCmd = Get-Command wsl -ErrorAction SilentlyContinue
$wslAvailable = [bool]$wslCmd

$providers = [ordered]@{}
foreach ($pair in @(
    @{ Name = "groq"; Key = "GROQ_API_KEY"; Model = "GROQ_MODEL" },
    @{ Name = "openrouter"; Key = "OPENROUTER_API_KEY"; Model = "OPENROUTER_MODEL" },
    @{ Name = "gemini"; Key = "GEMINI_API_KEY"; Model = "GEMINI_MODEL" },
    @{ Name = "tavily_research"; Key = "TAVILY_API_KEY"; Model = "" }
)) {
    $kSet = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable($pair.Key))
    $mSet = if ($pair.Model) { -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable($pair.Model)) } else { $false }
    $providers[$pair.Name] = [ordered]@{ api_key_present = $kSet; model_env_present = $mSet }
}

$report = [ordered]@{
    generated_at_utc = (Get-Date).ToUniversalTime().ToString("o")
    read_only        = $true
    project_path     = $ProjectPath
    git_commit       = $gitCommit
    windows          = [ordered]@{
        caption = $os.Caption
        version = $os.Version
        build   = $os.BuildNumber
    }
    hardware         = [ordered]@{
        cpu_name = $cpu.Name
        cores    = $cpu.NumberOfCores
        logical  = $cpu.NumberOfLogicalProcessors
        ram_gb   = [math]::Round($os.TotalVisibleMemorySize / 1MB, 2)
        gpus     = $gpus
        drives   = $drives
    }
    toolchains       = [ordered]@{
        python       = $pyVer
        node         = $nodeVer
        git          = $gitVer
        docker       = (Test-Cli "docker")
        wsl_cli      = $wslAvailable
        tailscale    = (Test-Cli "tailscale")
    }
    external_agents  = [ordered]@{
        hermes       = (Test-Cli "hermes")
        openclaw     = (Test-Cli "openclaw")
        noca         = (Test-Cli "noca")
        nemoclaw     = (Test-Cli "nemoclaw")
        openshell    = (Test-Cli "openshell")
        opensky      = (Test-Cli "opensky")
        open_skydive = (Test-Cli "skydive")
    }
    python_packages  = $pyPkgs
    windows_uia_com  = [bool]$pyPkgs["comtypes"] -and [bool]$pyPkgs["win32gui"]
    providers        = $providers
    telegram         = [ordered]@{
        token_present     = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable("TELEGRAM_BOT_TOKEN"))
        owner_id_present  = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable("TELEGRAM_OWNER_CHAT_ID"))
        polling_env_optin = ([Environment]::GetEnvironmentVariable("JARVIS_ENABLE_TELEGRAM_POLLING") -eq "1")
    }
    core_auth_token_present = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable("JARVIS_CORE_TOKEN"))
    secrets_printed  = $false
}

$outDir = Split-Path -Parent $JsonOut
if ($outDir -and -not (Test-Path $outDir)) {
    New-Item -ItemType Directory -Path $outDir -Force | Out-Null
}
$report | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $JsonOut -Encoding UTF8

Write-Host "=== JARVIS v0.5.1 RAJ PC Preflight (READ-ONLY) ===" -ForegroundColor Cyan
Write-Host ("OS      : {0} ({1})" -f $report.windows.caption, $report.windows.version)
Write-Host ("CPU/RAM : {0} | {1} GB RAM" -f $report.hardware.cpu_name, $report.hardware.ram_gb)
Write-Host ("GPU     : {0}" -f ($report.hardware.gpus -join ", "))
Write-Host ("Drives  : {0}" -f (($report.hardware.drives | ForEach-Object { "$($_.name): $($_.free_gb) GB free" }) -join " | "))
Write-Host ("Tools   : Python={0} | Node={1} | Git={2} | Docker={3} | WSL={4}" -f $pyVer, $nodeVer, $gitVer, $report.toolchains.docker.installed, $wslAvailable)
Write-Host ("Commit  : {0}" -f $gitCommit)
Write-Host ("WinUIA  : {0} | Playwright={1} | MCP_SDK={2}" -f $report.windows_uia_com, $pyPkgs["playwright"], $pyPkgs["mcp"])
Write-Host ("Agents  : Hermes={0} | OpenClaw={1} | NOCA={2} | NemoClaw={3} | OpenSky={4}" -f $report.external_agents.hermes.installed, $report.external_agents.openclaw.installed, $report.external_agents.noca.installed, $report.external_agents.nemoclaw.installed, $report.external_agents.opensky.installed)
Write-Host ("Report  : {0} (outside Git tracking; zero secrets printed)" -f $JsonOut) -ForegroundColor Green
