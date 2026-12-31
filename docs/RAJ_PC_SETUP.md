# RAJ PC Setup Guide (`E:\raj verma\Raj Projects\Jarvis`)

## 1. Sync Official Repository
```powershell
cd "E:\raj verma\Raj Projects\Jarvis"
git status
git pull origin main
```

## 2. Check Environment & Foundation (Read-Only)
```powershell
.\scripts\doctor.ps1
python -m pytest -v tests/test_foundation.py
python -m pytest -v tests/test_phase2_core.py
```

## 3. Start JARVIS Core on RAJ PC (Localhost Only)
```powershell
$env:JARVIS_CORE_TOKEN = "<generate-strong-random-token>"
$env:JARVIS_DEVICE_ROLE = "PC"
$env:JARVIS_DEVICE_ID = "raj-pc-primary"
.\scripts\start_brain.ps1 -Port 8788 -RegisterLocalDevice
```
Check health & readiness:
```powershell
Invoke-RestMethod http://127.0.0.1:8788/health
Invoke-RestMethod http://127.0.0.1:8788/ready
```
Stop cleanly:
```powershell
.\scripts\stop_brain.ps1
```

## 4. Register Laptop Node Against RAJ PC (Private Network / Tailscale Only)
Never expose port `8788` unauthenticated publicly. Over a private tunnel:
```powershell
$env:JARVIS_CORE_TOKEN = "<same-token>"
python devices/laptop_node.py --url "http://<PRIVATE_PC_IP>:8788" --device-id "raj-laptop-node"
```

## 5. Before Enabling Heavy Adapters
- Confirm GPU status (`Intel UHD` vs dedicated GPU), `C:`/`E:` free space, WSL2 + Docker status.
- Run head-to-head comparison of `Hermes Agent`, `OpenClaw`, `OpenSky`, and `NVIDIA NOCA` using [REPOSITORY_EVALUATION.md](REPOSITORY_EVALUATION.md).
- Keep **only ONE** Telegram receiver active.
