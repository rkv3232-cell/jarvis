<#
.SYNOPSIS
    Read-only diagnostic check for J.A.R.V.I.S 08 Desktop (v0.6.0).
#>
[CmdletBinding()]
param()

$desktopDir = Join-Path (Split-Path -Parent $PSScriptRoot) "desktop"
$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
$npmCmd = Get-Command npm -ErrorAction SilentlyContinue

$electronPaths = @(
    $env:JARVIS_ELECTRON_EXE,
    (Join-Path $desktopDir "node_modules\electron\dist\electron.exe"),
    "D:\AI-Assistant-App\node_modules\electron\dist\electron.exe"
) | Where-Object {
    $_ -and (Test-Path -LiteralPath $_) -and (Test-Path -LiteralPath (Join-Path (Split-Path -Parent $_) "resources.pak"))
}
$electronPaths = @($electronPaths)

$electronExe = if ($electronPaths.Count -gt 0) { $electronPaths[0] } else { $null }
$distExists = Test-Path -LiteralPath (Join-Path $desktopDir "dist\index.html")
$nmExists = Test-Path -LiteralPath (Join-Path $desktopDir "node_modules")

Write-Host "=== J.A.R.V.I.S 08 Desktop Doctor (READ-ONLY) ===" -ForegroundColor Cyan
Write-Host ("Node         : {0}" -f ($(if ($nodeCmd) { & $nodeCmd.Source -v } else { "MISSING" })))
Write-Host ("npm          : {0}" -f ($(if ($npmCmd) { & $npmCmd.Source -v } else { "MISSING" })))
Write-Host ("node_modules : {0}" -f $nmExists)
Write-Host ("dist/ built  : {0}" -f $distExists)
Write-Host ("Electron exe : {0}" -f ($(if ($electronExe) { $electronExe } else { "MISSING" })))
Write-Host ("Token env    : {0}" -f (-not [string]::IsNullOrWhiteSpace($env:JARVIS_CORE_TOKEN)))
