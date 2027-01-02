# JARVIS v1.0.0-rc4 — RAJ PC Deployment Readiness Package

> **Important:** Physical deployment on RAJ PC (`E:\raj verma\Raj Projects\Jarvis`) has **NOT** been performed yet (RAJ PC offline). All scripts were updated to `v1.0.0-rc4`, AST-parsed (`PARSE_ERRORS=0`), and dry-run verified on Laptop.

## Updated Scripts
1. **`scripts/raj_pc_preflight.ps1`** (`v1.0.0-rc4`, read-only):
   - Auto-prefers `.venv\Scripts\python.exe` (skips WindowsApps stub).
   - Verifies `requirements.txt` packages (`fastapi`, `uvicorn`, `pydantic`, `yaml`, `psutil`, `httpx`, `websockets`, `pytest`, `pypdf`, `docx`, `openpyxl`, `win32gui`, `win32crypt`, `comtypes`, `playwright`, `PIL`, `numpy`, `cv2`, `mcp`).
   - Checks `desktop/dist/index.html`, `desktop/node_modules/electron/dist/electron.exe`, `%LOCALAPPDATA%\ms-playwright\chromium*`, `Microsoft.WindowsNotepad`, and `Microsoft.WindowsCalculator`.
   - Probes external checkouts (`hermes-agent`, `openclaw`, `NOCA`, `NemoClaw`, `opensky`) safely without throwing on missing drives.
   - Prints zero secret values; reports whether a local `provider_secrets.dpapi` exists (never copies Laptop vault!).
2. **`scripts/raj_pc_setup_launcher.ps1`** (`v1.0.0-rc4`, `-DryRun` default):
   - Lists missing prerequisites without auto-installing, altering firewalls, or starting persistent services.
   - Outputs copy-paste manual steps for fresh `.venv`, Desktop build, fresh DPAPI vault, startup, and rollback (`git checkout 2bfb152`).
3. **`scripts/raj_pc_discover_agents.ps1`** (`v1.0.0-rc4`, read-only):
   - Checks both PATH binaries and cloned folders under `E:\raj verma\Raj Projects` / repo parent.

## Laptop Dry-Run Result (`2027-01-02`)
- `PS1_PARSE_ERRORS=0` across all scripts in `scripts/`.
- `schema_version: 1.0.0-rc4`, `Desktop: dist=True | electron=True | playwright_cache=True`, `Apps: Notepad=True (11.2609.14.0) | Calculator=True (11.2607.0.0)`, `WinUIA: True`, `secrets_printed: false`.
- Only manual item flagged: `env: JARVIS_CORE_TOKEN` (generate a fresh random token per host).

## Rollback Plan
- Code rollback: `git checkout 2bfb152` (zero destructive DB migrations in `v1.0.0-rc4`).
- Clean shutdown: `.\scripts\stop_desktop.ps1`, `.\scripts\stop_brain.ps1`, `.\scripts\stop_node.ps1` (terminates only JARVIS-owned PIDs).
