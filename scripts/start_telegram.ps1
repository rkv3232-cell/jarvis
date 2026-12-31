# scripts/start_telegram.ps1 — Explicit OPT-IN Telegram Polling Launcher
# Refuses to start if JARVIS_ENABLE_TELEGRAM_POLLING != 1 or tokens/allowlist are missing.
# Never prints tokens or bot URLs.

[CmdletBinding()]
param(
    [string]$DataDir = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not $DataDir) { $DataDir = Join-Path $RepoRoot "data" }

if ($env:JARVIS_ENABLE_TELEGRAM_POLLING -ne "1") {
    Write-Output "REFUSED: Set JARVIS_ENABLE_TELEGRAM_POLLING=1 explicitly after confirming zero competing receivers/webhooks."
    exit 2
}
if (-not $env:TELEGRAM_BOT_TOKEN -or -not $env:TELEGRAM_OWNER_CHAT_ID) {
    Write-Output "REFUSED: TELEGRAM_BOT_TOKEN and TELEGRAM_OWNER_CHAT_ID must be set in local env."
    exit 2
}

$lockFile = Join-Path $DataDir "telegram_receiver.lock"
if (Test-Path $lockFile) {
    Write-Output "REFUSED: Receiver lock already exists ($lockFile)."
    exit 2
}

Write-Output "READY_TO_POLL: Preflight passed (run Python TelegramPollingRunner only after webhook verification via telegram_doctor.ps1)."
exit 0
