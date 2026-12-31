# scripts/telegram_doctor.ps1 — Read-only Telegram readiness diagnostic (NEVER prints tokens/URLs).

[CmdletBinding()]
param(
    [string]$DataDir = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not $DataDir) { $DataDir = Join-Path $RepoRoot "data" }

$tokPresent = [bool]($env:TELEGRAM_BOT_TOKEN -and $env:TELEGRAM_BOT_TOKEN.Trim())
$chatPresent = [bool]($env:TELEGRAM_OWNER_CHAT_ID -and $env:TELEGRAM_OWNER_CHAT_ID.Trim())
$optIn = ($env:JARVIS_ENABLE_TELEGRAM_POLLING -eq "1")
$lockExists = Test-Path (Join-Path $DataDir "telegram_receiver.lock")

Write-Output "=== JARVIS Telegram Doctor (Sanitized) ==="
Write-Output "token_configured          : $tokPresent"
Write-Output "owner_allowlist_configured: $chatPresent"
Write-Output "explicit_polling_opt_in   : $optIn"
Write-Output "receiver_lock_exists      : $lockExists"
Write-Output "status                    : $(if ($tokPresent -and $chatPresent -and -not $lockExists) { 'CONFIGURED_STOPPED' } else { 'NOT_ACTIVE_OR_MISSING_CONFIG' })"
