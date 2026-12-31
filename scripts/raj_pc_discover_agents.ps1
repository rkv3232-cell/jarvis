<#
.SYNOPSIS
    Non-destructive agent & tooling discovery script for RAJ PC (no installs, no auto-start).
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "SilentlyContinue"
Write-Host "=== JARVIS v0.5.0 Agent & Tooling Discovery ===" -ForegroundColor Cyan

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

foreach ($t in $tools) {
    $found = Get-Command $t.Cmd -ErrorAction SilentlyContinue
    if ($found) {
        Write-Host ("[FOUND]   {0,-12} -> {1}" -f $t.Name, $found.Source) -ForegroundColor Green
    } else {
        Write-Host ("[MISSING] {0,-12}" -f $t.Name) -ForegroundColor Yellow
    }
}

Write-Host "`nEnv key presence (values NOT printed):" -ForegroundColor Cyan
foreach ($k in @("GROQ_API_KEY","OPENROUTER_API_KEY","GEMINI_API_KEY","TELEGRAM_BOT_TOKEN","TELEGRAM_OWNER_CHAT_ID","JARVIS_CORE_TOKEN")) {
    $present = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable($k))
    Write-Host ("  {0,-24}: {1}" -f $k, $present)
}

Write-Host "`nDiscovery complete. Nothing was installed, modified, or started." -ForegroundColor Cyan
