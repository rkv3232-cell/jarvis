<#
.SYNOPSIS
    Non-destructive agent & tooling discovery script for RAJ PC (JARVIS v1.0.0-rc4).
    Checks both PATH binaries AND sibling/E:\ cloned checkouts read-only (zero installs, zero auto-start).
#>
[CmdletBinding()]
param(
    [string]$ProjectsRoot = "E:\raj verma\Raj Projects"
)

$ErrorActionPreference = "SilentlyContinue"
Write-Host "=== JARVIS v1.0.0-rc4 Agent & Tooling Discovery (READ-ONLY) ===" -ForegroundColor Cyan

$tools = @(
    @{ Name = "python"; Cmd = "python" },
    @{ Name = "node"; Cmd = "node" },
    @{ Name = "git"; Cmd = "git" },
    @{ Name = "hermes"; Cmd = "hermes" },
    @{ Name = "openclaw"; Cmd = "openclaw" },
    @{ Name = "opensky"; Cmd = "opensky" },
    @{ Name = "skydive"; Cmd = "skydive" },
    @{ Name = "noca"; Cmd = "noca" },
    @{ Name = "nemoclaw"; Cmd = "nemoclaw" },
    @{ Name = "openshell"; Cmd = "openshell" },
    @{ Name = "tailscale"; Cmd = "tailscale" }
)

Write-Host "PATH binaries:" -ForegroundColor Cyan
foreach ($t in $tools) {
    $found = Get-Command $t.Cmd -ErrorAction SilentlyContinue
    if ($found) {
        Write-Host ("  [FOUND]   {0,-12} -> {1}" -f $t.Name, $found.Source) -ForegroundColor Green
    } else {
        Write-Host ("  [MISSING] {0,-12}" -f $t.Name) -ForegroundColor Yellow
    }
}

Write-Host ("`nCloned folders (under {0} or repo parent):" -f $ProjectsRoot) -ForegroundColor Cyan
$parent = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$hasRoot = $false
try { $hasRoot = [System.IO.Directory]::Exists($ProjectsRoot) } catch { $hasRoot = $false }
foreach ($dirName in @("hermes-agent", "openclaw", "NOCA", "NemoClaw", "opensky", "open-skydive")) {
    $p1 = Join-Path $ProjectsRoot $dirName
    $p2 = Join-Path $parent $dirName
    $e1 = if ($hasRoot) { [System.IO.Directory]::Exists($p1) } else { $false }
    $e2 = [System.IO.Directory]::Exists($p2)
    if ($e1) {
        Write-Host ("  [CLONED]  {0,-14} -> {1}" -f $dirName, $p1) -ForegroundColor Green
    } elseif ($e2) {
        Write-Host ("  [CLONED]  {0,-14} -> {1}" -f $dirName, $p2) -ForegroundColor Green
    } else {
        Write-Host ("  [ABSENT]  {0,-14}" -f $dirName) -ForegroundColor Yellow
    }
}

Write-Host "`nEnv key presence (values NOT printed):" -ForegroundColor Cyan
foreach ($k in @("OPENROUTER_API_KEY","GROQ_API_KEY","GEMINI_API_KEY","TELEGRAM_BOT_TOKEN","TELEGRAM_OWNER_CHAT_ID","JARVIS_CORE_TOKEN")) {
    $present = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable($k))
    Write-Host ("  {0,-24}: {1}" -f $k, $present)
}

Write-Host "`nDiscovery complete. Nothing was installed, modified, or started." -ForegroundColor Cyan
