# RAJ PC Setup Guide (`E:\raj verma\Raj Projects\Jarvis`, v0.4.0)

## 1. Sync & Verify
```powershell
cd "E:\raj verma\Raj Projects\Jarvis"
git pull origin main
.\scripts\doctor.ps1
python -m pytest -q tests/test_foundation.py
python -m pytest -q tests/test_phase2_core.py
python -m pytest -q tests/test_phase3_engine.py
python -m pytest -q tests/test_phase4_connectivity.py
```

## 2. Check Providers, Telegram & Node Readiness (Read-Only, Sanitized)
```powershell
python scripts/provider_doctor.py
.\scripts\telegram_doctor.ps1
.\scripts\node_doctor.ps1
```

## 3. Start Core on RAJ PC (Localhost Only Default)
```powershell
$env:JARVIS_CORE_TOKEN = "<strong-random-token>"
$env:JARVIS_DEVICE_ROLE = "PC"
$env:JARVIS_DEVICE_ID = "raj-pc-primary"
.\scripts\start_brain.ps1 -Port 8788 -RegisterLocalDevice
```

## 4. Connect Laptop Node Over Private Network (Tailscale / Private LAN Only)
Never expose `8788` unauthenticated publicly! Over an authorized private tunnel:
```powershell
$env:JARVIS_CORE_TOKEN = "<same-token>"
.\scripts\start_node.ps1 -WsUrl "ws://<PRIVATE_PC_IP>:8788/ws/node" -DeviceId "raj-laptop-node" -DeviceClass LAPTOP -DisplayName "RAJ Laptop"
```

## 5. Opt-In Telegram Polling (ONLY After Confirming Zero Competing Receivers/Webhooks)
```powershell
$env:JARVIS_ENABLE_TELEGRAM_POLLING = "1"
.\scripts\start_telegram.ps1
```
Stop scripts: `.\scripts\stop_brain.ps1`, `.\scripts\stop_node.ps1`, `.\scripts\stop_telegram.ps1`.
