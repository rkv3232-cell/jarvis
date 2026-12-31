# RAJ PC Setup Guide (`E:\raj verma\Raj Projects\Jarvis`, v0.5.1)

## 1. Sync & Read-Only Preflight
```powershell
cd "E:\raj verma\Raj Projects\Jarvis"
git pull origin main
.\scripts\raj_pc_setup_launcher.ps1 -DryRun
```
The preflight writes a sanitized JSON report to `$HOME\.jarvis\reports\raj_pc_preflight.json` (outside Git tracking; zero secrets printed).

## 2. Verify All 6 Test Suites
```powershell
python -m pytest -q tests/test_foundation.py tests/test_phase2_core.py tests/test_phase3_engine.py tests/test_phase4_connectivity.py tests/test_phase5_integration.py tests/test_phase6a_hardening.py
```

## 3. Configure Cloud Providers Securely (Optional, Hidden Input)
```powershell
python scripts/configure_provider.py --provider groq --dry-run
python scripts/configure_provider.py --provider groq
python scripts/provider_doctor.py
```

## 4. Historical Read-Only Memory Paths
Copy `config/memory_paths.example.yaml` outside Git tracking (or export env vars like `CHATGPT_HISTORY_DB`). Never commit real DBs or enable writes on legacy DBs.

## 5. Start Core, Node & Opt-In Telegram
```powershell
$env:JARVIS_CORE_TOKEN = "<strong-random-token>"
$env:JARVIS_DEVICE_ROLE = "PC"
$env:JARVIS_DEVICE_ID = "raj-pc-primary"
.\scripts\start_brain.ps1 -Port 8788 -RegisterLocalDevice
```
Connect Laptop node over Tailscale / private LAN only (`start_node.ps1`), and enable Telegram polling only after confirming zero competing receivers/webhooks (`start_telegram.ps1`).
