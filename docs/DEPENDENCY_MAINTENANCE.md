# JARVIS v0.6.2 — Dependency Maintenance Report (Phase 06B-3)

## Summary (Before vs After)
| Ecosystem | Manifest | Before | After | Scope |
| :--- | :--- | :--- | :--- | :--- |
| **npm (`desktop/`)** | `desktop/package.json` + `package-lock.json` | **`47` advisories (`14 high, 24 moderate, 9 low`)** *(GitHub Dependabot reported `46`: `14 high, 23 moderate, 9 low`)* | **`0` advisories (`0 critical, 0 high, 0 moderate, 0 low`)** | `devDependencies` (`electron`) + transitive `extract-zip` |
| **GitHub Dependabot API** | `repos/rkv3232-cell/jarvis/dependabot/alerts` | **`INACCESSIBLE`** (`gh` CLI not installed on Laptop) | Verified via local `npm audit --json` | Re-verify GitHub banner after push to `origin/main` |
| **Python (`requirements.txt`)** | `requirements.txt` | `pip-audit` not installed on Laptop (`C:` untouched) | Key runtime versions inventoried below | No blind force upgrades executed |

## Exact Packages Changed (`desktop/`)
- **`electron`: `35.7.5` → `45.8.3`** (`devDependencies`, direct)
  - Replaces transitive `extract-zip` (`<=2.0.1`, 2 high symlink traversal advisories) with `@electron-internal/extract-zip` (`^1.0.1`).
  - Removed **`59`** obsolete transitive packages, added **`3`**, changed **`5`**.
  - **All `47` advisories resolved** (including 14 high: renderer/sandbox/protocol/eMudhra cert mitigations, plus 24 moderate & 9 low).
  - **Note on Electron 45 binary install:** Electron 45 removed the automatic `postinstall` script (security hardening) and exposes `bin.install-electron` (`node node_modules/electron/install.js`). On this Laptop, `electron-v45.8.3-win32-x64.zip` (`158,593,296` bytes) was downloaded strictly to `D:\Agent anti\.electron_cache`, SHA-256 verified against `node_modules/electron/checksums.json`, and extracted to `desktop\node_modules\electron\dist\`.
  - **Compatibility confirmed:** `preload.cjs` and `hudPreload.cjs` use zero removed sandboxed globals (`Buffer`, `events`, `timers`, `url`, `setImmediate`, `clearImmediate`). `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`, CSP/navigation locks, and IPC allowlists remain fully intact.

## Unchanged npm Packages (Zero Vulnerabilities, Avoided Major Churn)
- `react` / `react-dom` (`^19.0.0`), `@vitejs/plugin-react` (`4.7.0`, latest `6.4.0`), `vite` (`6.4.6`, latest `8.4.6`), `typescript` (`5.9.3`, latest `7.1.2`).
- npm 11 warned `esbuild@0.25.12` postinstall script not covered by `allowScripts`; build (`tsc --noEmit && vite build`) succeeded cleanly (`2.53 s`).

## Python Manifest Inventory (`pip list`, `pip-audit` unavailable)
- `fastapi 0.115.12`, `starlette 0.41.3`, `uvicorn 0.34.2`, `pydantic 2.13.4`, `httpx 0.28.1`, `websockets 16.1`, `cryptography 50.0.2`, `anyio 4.14.2`, `certifi 2026.7.22`, `requests 2.34.2`, `urllib3 2.7.0`, `pillow 11.1.0`, `pypdf 5.4.0`, `python-docx 1.1.2`, `openpyxl 3.1.5`, `playwright 1.49.1`, `psutil 6.1.1`, `pywin32 308`, `PyYAML 6.0.3`, `pytest 9.2.0`, `python-multipart 0.0.20`, `aiohttp 3.14.5`.
- **Limitation:** `pip-audit` is not installed on this Laptop; Python advisory scanning should be run inside CI or RAJ PC venv (`E:`) before production cutover.
