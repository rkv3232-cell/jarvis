# scripts/setup_check.ps1 — Portable Read-Only Preflight Check (Laptop & RAJ PC)
# Never installs software, restarts services, modifies settings, or touches Aadhaar UCL resources.

[CmdletBinding()]
param(
    [string]$RepoRoot = "",
    [switch]$Json
)

$ErrorActionPreference = "SilentlyContinue"

if (-not $RepoRoot) {
    $RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
}

function Find-RealPython {
    $candidates = @()
    $cmd = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($cmd) { $candidates += $cmd.Source }
    $localPy = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
    if (Test-Path $localPy) { $candidates += $localPy }
    $localPy311 = Join-Path $env:LOCALAPPDATA "Programs\Python\Python311\python.exe"
    if (Test-Path $localPy311) { $candidates += $localPy311 }
    foreach ($c in ($candidates | Select-Object -Unique)) {
        if ($c -and ($c -notmatch "WindowsApps\\python\.exe$")) {
            return $c
        }
    }
    return $null
}

$os = Get-CimInstance Win32_OperatingSystem
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$gpus = @(Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name })
$drives = @(Get-PSDrive -PSProvider FileSystem | Where-Object { $null -ne $_.Free } | ForEach-Object {
    [ordered]@{
        drive   = $_.Name
        free_gb = [math]::Round($_.Free / 1GB, 2)
        used_gb = [math]::Round($_.Used / 1GB, 2)
    }
})

$pyExe = Find-RealPython
$pyVer = if ($pyExe) { (& $pyExe --version 2>&1 | Out-String).Trim() } else { "NOT_FOUND" }

$nodeCmd = Get-Command node.exe -ErrorAction SilentlyContinue
$nodeVer = if ($nodeCmd) { (& $nodeCmd.Source --version 2>&1 | Out-String).Trim() } else { "NOT_FOUND" }

$gitCmd = Get-Command git.exe -ErrorAction SilentlyContinue
$gitVer = if ($gitCmd) { (& $gitCmd.Source --version 2>&1 | Out-String).Trim() } else { "NOT_FOUND" }

$dockerCmd = Get-Command docker.exe -ErrorAction SilentlyContinue
$wslCmd = Get-Command wsl.exe -ErrorAction SilentlyContinue

$pyDeps = [ordered]@{}
if ($pyExe) {
    $depJson = (& $pyExe -c "import importlib.util as u, json; pkgs=['yaml','pydantic','pytest','fastapi','httpx']; print(json.dumps({p: bool(u.find_spec(p)) for p in pkgs}))" 2>$null)
    if ($depJson) {
        $parsed = $depJson | ConvertFrom-Json
        foreach ($prop in $parsed.PSObject.Properties) {
            $pyDeps[$prop.Name] = [bool]$prop.Value
        }
    }
}

$requiredConfigs = @(
    "config\SOUL.md",
    "config\safety_policy.md",
    "config\model_routing.yaml",
    ".env.example"
)
$configStatus = [ordered]@{}
foreach ($rel in $requiredConfigs) {
    $configStatus[$rel] = Test-Path (Join-Path $RepoRoot $rel)
}

# Read-only port checks (do not probe auth/private services)
$ports = [ordered]@{}
foreach ($port in @(8000, 8001, 8002, 18789)) {
    $listening = $false
    try {
        $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
        if ($conn) { $listening = $true }
    } catch { }
    $ports["$port"] = $listening
}

$missing = @()
if (-not $pyExe) { $missing += "python.exe (non-Store)" }
if (-not $gitCmd) { $missing += "git.exe" }
if (-not $nodeCmd) { $missing += "node.exe (optional for OpenClaw/OpenSky)" }
foreach ($k in $pyDeps.Keys) {
    if (-not $pyDeps[$k]) { $missing += "python-pkg:$k" }
}
foreach ($k in $configStatus.Keys) {
    if (-not $configStatus[$k]) { $missing += "file:$k" }
}

$result = [ordered]@{
    mode            = "read_only"
    repo_root       = $RepoRoot
    windows         = [ordered]@{
        caption = $os.Caption
        version = $os.Version
        build   = $os.BuildNumber
    }
    hardware        = [ordered]@{
        cpu     = if ($cpu) { $cpu.Name.Trim() } else { "UNKNOWN" }
        ram_gb  = if ($os) { [math]::Round($os.TotalVisibleMemorySize / 1MB, 2) } else { 0 }
        gpus    = $gpus
        drives  = $drives
    }
    tools           = [ordered]@{
        python      = [ordered]@{ path = $pyExe; version = $pyVer }
        node        = [ordered]@{ path = if ($nodeCmd) { $nodeCmd.Source } else { $null }; version = $nodeVer }
        git         = [ordered]@{ path = if ($gitCmd) { $gitCmd.Source } else { $null }; version = $gitVer }
        docker      = [bool]$dockerCmd
        wsl         = [bool]$wslCmd
    }
    python_packages = $pyDeps
    configs         = $configStatus
    local_ports     = $ports
    missing         = $missing
    status          = if ($missing.Count -eq 0) { "READY" } else { "MISSING_ITEMS" }
}

if ($Json) {
    $result | ConvertTo-Json -Depth 6
} else {
    Write-Output "=== JARVIS Read-Only Setup Check ==="
    Write-Output "Repo Root : $($result.repo_root)"
    Write-Output "OS        : $($result.windows.caption) (Build $($result.windows.build))"
    Write-Output "CPU       : $($result.hardware.cpu)"
    Write-Output "RAM       : $($result.hardware.ram_gb) GB"
    Write-Output "GPUs      : $($result.hardware.gpus -join ', ')"
    foreach ($d in $result.hardware.drives) {
        Write-Output "Drive $($d.drive):  $($d.free_gb) GB free / $($d.used_gb) GB used"
    }
    Write-Output "Python    : $($result.tools.python.version) ($($result.tools.python.path))"
    Write-Output "Node      : $($result.tools.node.version)"
    Write-Output "Git       : $($result.tools.git.version)"
    Write-Output "Docker    : $($result.tools.docker) | WSL: $($result.tools.wsl)"
    Write-Output "Missing   : $(if ($missing.Count -eq 0) { 'None' } else { $missing -join ', ' })"
    Write-Output "Status    : $($result.status)"
}
