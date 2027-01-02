# RAJ PC Setup Guide (`E:\raj verma\Raj Projects\Jarvis`, `v1.0.0-rc4`)

## 1. Sync & Read-Only Preflight
```powershell
cd "E:\raj verma\Raj Projects\Jarvis"
git pull origin main
.\scripts\raj_pc_setup_launcher.ps1 -DryRun
.\scripts\raj_pc_discover_agents.ps1
```
Writes sanitized JSON to `$HOME\.jarvis\reports\raj_pc_preflight.json` (outside Git tracking; zero secrets printed).

## 2. Fresh Virtual Environment & Desktop Build Check
```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
# Only if Chromium cache missing on RAJ PC:
.\.venv\Scripts\python -m playwright install chromium

cd desktop
npm ci
node node_modules/electron/install.js
npm run build
cd ..
```

## 3. Run Regression Verification
```powershell
.\.venv\Scripts\python -m pytest -q
```

## 4. Configure Fresh DPAPI Provider Vault (NEVER Copy Laptop Vault!)
```powershell
.\.venv\Scripts\python scripts\configure_provider.py --provider openrouter
.\.venv\Scripts\python scripts\configure_provider.py --provider groq
.\.venv\Scripts\python scripts\provider_doctor.py
```

## 5. Start Core, Pair Node & Launch Desktop
```powershell
$env:JARVIS_CORE_TOKEN = "<strong-random-token-unique-to-raj-pc>"
$env:JARVIS_DEVICE_ROLE = "PC"
$env:JARVIS_DEVICE_ID = "raj-pc-primary"
.\scripts\start_brain.ps1 -Port 8788 -RegisterLocalDevice
.\scripts\start_desktop.ps1
```
Pair Laptop over Tailscale / private LAN only (`start_node.ps1`). Keep Telegram opt-in disabled unless single-receiver cutover is confirmed.

## 6. Clean Shutdown & Rollback
```powershell
.\scripts\stop_desktop.ps1
.\scripts\stop_brain.ps1
git checkout 2bfb152   # rollback (no destructive DB migrations)
```
