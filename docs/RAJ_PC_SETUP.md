# RAJ PC Setup Guide (`E:\raj verma\Raj Projects\Jarvis`, v0.5.0)

## 1. Sync & Non-Destructive Discovery
```powershell
cd "E:\raj verma\Raj Projects\Jarvis"
git pull origin main
.\scripts\doctor.ps1
.\scripts\raj_pc_discover_agents.ps1
```

## 2. Verify All 5 Test Suites
```powershell
python -m pytest -q tests/test_foundation.py tests/test_phase2_core.py tests/test_phase3_engine.py tests/test_phase4_connectivity.py tests/test_phase5_integration.py
```

## 3. Check Providers, Telegram & Node Readiness (Read-Only, Sanitized)
```powershell
python scripts/provider_doctor.py
.\scripts\telegram_doctor.ps1
.\scripts\node_doctor.ps1
```

## 4. Start Core on RAJ PC (Localhost Only Default)
```powershell
$env:JARVIS_CORE_TOKEN = "<strong-random-token>"
$env:JARVIS_DEVICE_ROLE = "PC"
$env:JARVIS_DEVICE_ID = "raj-pc-primary"
.\scripts\start_brain.ps1 -Port 8788 -RegisterLocalDevice
```

## 5. Optional MCP `stdio` Integration (e.g. for Hermes Agent)
```powershell
python -m mcp_server.server --repo-root "E:\raj verma\Raj Projects\Jarvis"
```
Map only narrow tools (`build_mcp_client_entry` in `adapters/hermes_adapter.py`). Never expose shell or secrets.

## 6. Connect Laptop Node Over Private Network (Tailscale / Private LAN Only)
```powershell
$env:JARVIS_CORE_TOKEN = "<same-token>"
.\scripts\start_node.ps1 -WsUrl "ws://<PRIVATE_PC_IP>:8788/ws/node" -DeviceId "raj-laptop-node" -DeviceClass LAPTOP -DisplayName "RAJ Laptop"
```

## 7. Opt-In Telegram Polling (ONLY After Confirming Zero Competing Receivers/Webhooks)
```powershell
$env:JARVIS_ENABLE_TELEGRAM_POLLING = "1"
.\scripts\start_telegram.ps1
```
Stop scripts: `.\scripts\stop_brain.ps1`, `.\scripts\stop_node.ps1`, `.\scripts\stop_telegram.ps1`.
