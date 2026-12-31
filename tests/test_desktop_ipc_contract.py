"""Desktop IPC security & API contract checks (runs everywhere, zero Electron required)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DESKTOP_DIR = REPO_ROOT / "desktop"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def test_electron_security_hardening_static() -> None:
    main_js = (DESKTOP_DIR / "electron" / "main.cjs").read_text(encoding="utf-8")
    preload_js = (DESKTOP_DIR / "electron" / "preload.cjs").read_text(encoding="utf-8")
    index_html = (DESKTOP_DIR / "index.html").read_text(encoding="utf-8")

    # Strict Electron isolation on main + pet windows
    assert main_js.count("contextIsolation: true") >= 2
    assert main_js.count("nodeIntegration: false") >= 2
    assert main_js.count("sandbox: true") >= 2
    assert "setWindowOpenHandler" in main_js
    assert "will-navigate" in main_js
    assert "Content-Security-Policy" in index_html

    # Zero camera / silent screen capture / raw token leak to renderer
    assert "ensureCameraServer" not in preload_js
    assert "captureScreenJpeg" not in preload_js
    assert "authToken:" not in main_js.split("ipcMain.handle('jarvis:get-meta'")[1].split("ipcMain.handle('jarvis:api'")[0]


def test_desktop_frontend_no_localstorage_secrets() -> None:
    src_files = list((DESKTOP_DIR / "src").rglob("*.ts")) + list((DESKTOP_DIR / "src").rglob("*.tsx"))
    assert len(src_files) >= 6
    for fp in src_files:
        txt = fp.read_text(encoding="utf-8")
        assert "geminiApiKey" not in txt, f"Found legacy geminiApiKey in {fp}"
        assert "jarvis_secret_token" not in txt, f"Found legacy token key in {fp}"
        assert "railway.app" not in txt, f"Found obsolete railway URL in {fp}"
        assert "localStorage.setItem('voice_core" not in txt


def test_desktop_allowed_routes_exist_in_fastapi() -> None:
    api_src = (REPO_ROOT / "core" / "api.py").read_text(encoding="utf-8")
    main_js = (DESKTOP_DIR / "electron" / "main.cjs").read_text(encoding="utf-8")
    # Every fixed route prefix in Electron allowlist must correspond to a real route in core/api.py
    expected = [
        "/health", "/ready", "/api/version", "/api/capabilities", "/api/commands",
        "/api/tasks", "/api/devices", "/api/mesh/health", "/api/providers/status",
        "/api/providers/capabilities", "/api/skills", "/api/system/status",
        "/api/chat", "/api/chat/stream", "/api/conversations", "/api/memory/search",
        "/api/memory", "/api/documents/analyze", "/api/reminders",
        "/api/scheduler/status", "/api/channels/status", "/api/adapters/status",
        "/api/research/fetch",
    ]
    for route in expected:
        assert f'"{route}"' in api_src, f"Route missing in core/api.py: {route}"
        js_escaped = route.replace("/", r"\/")
        assert js_escaped in main_js or route in main_js, f"Route missing in main.cjs allowlist: {route}"


def test_desktop_dist_bundle_present() -> None:
    assert (DESKTOP_DIR / "dist" / "index.html").exists()
    assets = list((DESKTOP_DIR / "dist" / "assets").glob("*.js"))
    assert len(assets) >= 1
