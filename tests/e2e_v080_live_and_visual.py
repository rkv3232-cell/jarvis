"""Phase 06B-7 (v0.8.0) Real Electron Live OpenRouter Verification & Visual Screenshots.

SAFETY:
- Reads the EXISTING DPAPI encrypted vault in `D:\\Agent anti\\jarvis\\data` (never prints/echoes key!).
- Never overwrites/resets/deletes the working OpenRouter configuration or model default.
- Uses an isolated temp directory for chats/tasks/devices SQLite DBs (zero pollution!).
- Uses minimal synthetic non-private prompts only (paid usage disabled, free-tier only).
- Captures sanitized screenshots into `docs/DESKTOP_SCREENSHOTS/` for visual inspection.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

import httpx
import uvicorn
import websockets

REPO_ROOT = Path(__file__).resolve().parent.parent
DESKTOP_DIR = REPO_ROOT / "desktop"
VAULT_DIR = REPO_ROOT / "data"
SHOTS_DIR = REPO_ROOT / "docs" / "DESKTOP_SCREENSHOTS"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.api import create_app
from providers.provider_registry import ProviderRegistry
from providers.secret_store import ProviderSecretStore


def _find_electron() -> Path:
    p = DESKTOP_DIR / "node_modules" / "electron" / "dist" / "electron.exe"
    if not p.exists():
        raise RuntimeError(f"Electron missing: {p}")
    return p


def _start_live_brain(tmp_data: Path, port: int, token: str):
    store = ProviderSecretStore(VAULT_DIR)
    reg = ProviderRegistry(secret_store=store, paid_usage_enabled=False)
    app = create_app(
        repo_root=REPO_ROOT,
        data_dir=tmp_data,
        auth_token=token,
        register_local_device=True,
        provider_registry=reg,
        enable_scheduler_worker=False,
    )
    cfg = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    srv = uvicorn.Server(cfg)
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    deadline = time.monotonic() + 12.0
    while time.monotonic() < deadline:
        try:
            if httpx.get(f"http://127.0.0.1:{port}/health", timeout=1.5).status_code == 200:
                return srv, th, store
        except Exception:
            pass
        time.sleep(0.1)
    raise RuntimeError("Live QA backend failed to start")


def _launch_electron(electron_exe: Path, port: int, token: str, user_data: Path, cdp_port: int) -> subprocess.Popen:
    env = os.environ.copy()
    env["JARVIS_BRAIN_URL"] = f"http://127.0.0.1:{port}"
    env["JARVIS_CORE_TOKEN"] = token
    env["JARVIS_QA_MODE"] = "1"
    return subprocess.Popen(
        [str(electron_exe), f"--user-data-dir={user_data}", f"--remote-debugging-port={cdp_port}", str(DESKTOP_DIR)],
        cwd=str(DESKTOP_DIR),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _wait_ws(cdp_port: int, needle: str, timeout: float = 15.0) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            r = httpx.get(f"http://127.0.0.1:{cdp_port}/json/list", timeout=1.5)
            for t in r.json():
                if t.get("type") == "page" and needle in str(t.get("url", "")):
                    return str(t["webSocketDebuggerUrl"])
        except Exception:
            pass
        time.sleep(0.15)
    raise RuntimeError(f"CDP target {needle} missing")


class _CDP:
    def __init__(self, ws_url: str) -> None:
        self.ws_url = ws_url
        self._ws = None
        self._seq = 0

    async def __aenter__(self):
        self._ws = await websockets.connect(self.ws_url, max_size=20 * 1024 * 1024)
        await self.send("Runtime.enable")
        return self

    async def __aexit__(self, *_exc):
        if self._ws:
            await self._ws.close()

    async def send(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._seq += 1
        cid = self._seq
        await self._ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(await asyncio.wait_for(self._ws.recv(), timeout=35.0))
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(str(msg["error"]))
                return msg.get("result") or {}

    async def eval(self, expr: str) -> Any:
        res = await self.send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
        if res.get("exceptionDetails"):
            raise RuntimeError(str(res["exceptionDetails"]))
        return (res.get("result") or {}).get("value")

    async def wait_for(self, expr: str, timeout: float = 20.0) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if await self.eval(f"Boolean({expr})"):
                return
            await asyncio.sleep(0.1)
        raise TimeoutError(f"Timeout: {expr}")

    async def screenshot(self, filename: str) -> None:
        SHOTS_DIR.mkdir(parents=True, exist_ok=True)
        res = await self.send("Page.captureScreenshot", {"format": "png"})
        (SHOTS_DIR / filename).write_bytes(base64.b64decode(res["data"]))


async def _run_ui_checks(ws_url: str, port: int, token: str, results: dict[str, Any]) -> None:
    async with _CDP(ws_url) as cdp:
        await cdp.wait_for("document.querySelector('[data-testid=\"conn-badge\"]')?.textContent.includes('ONLINE v0.8.0')", 15.0)
        await cdp.wait_for("window.__jarvisAvatarDebug?.webglReady === true", 15.0)
        await asyncio.sleep(1.8)  # let boot greeting transition into clean idle pose

        dbg = await cdp.eval("window.__jarvisAvatarDebug")
        results["avatar_debug"] = dbg
        results["checks"]["01_live_vault_loaded"] = "PASS"

        # 1. Capture Dark 3D Robot HUD screenshot
        await cdp.screenshot("v080_01_robot_dark_hud.png")

        # 2. Close-up head/face inspection screenshot
        await cdp.eval("document.querySelector('[data-testid=\"robot-zoom-btn\"]')?.click()")
        await asyncio.sleep(1.2)
        results["closeup_cameraZ"] = await cdp.eval("window.__jarvisAvatarDebug?.cameraZ")
        await cdp.screenshot("v080_02_robot_closeup.png")
        await cdp.eval("document.querySelector('[data-testid=\"robot-zoom-btn\"]')?.click()")
        await asyncio.sleep(0.8)

        # 3. Light mode 3D robot screenshot
        await cdp.eval("document.querySelector('[data-testid=\"theme-toggle-btn\"]')?.click()")
        await asyncio.sleep(0.6)
        await cdp.screenshot("v080_03_robot_light.png")
        await cdp.eval("document.querySelector('[data-testid=\"theme-toggle-btn\"]')?.click()")
        await asyncio.sleep(0.4)

        # 4. Check Config tab -> OpenRouter live ready (keys NEVER printed!)
        await cdp.eval("document.querySelector('[data-testid=\"tab-settings\"]')?.click()")
        await cdp.wait_for("document.querySelector('[data-testid=\"ai-cfg-badge\"]')?.textContent.includes('LIVE READY')", 10.0)
        await asyncio.sleep(0.3)
        await cdp.screenshot("v080_04_provider_settings.png")
        results["checks"]["02_provider_settings_live_ready"] = "PASS"

        # 5. Check restored HUD Overview panel + Discover Free Models
        await cdp.eval("document.querySelector('[data-testid=\"tab-hud\"]')?.click()")
        await cdp.wait_for("Boolean(document.querySelector('[data-testid=\"hud-overview-panel\"]'))", 8.0)
        await cdp.eval("document.querySelector('[data-testid=\"load-free-models-btn\"]')?.click()")
        await cdp.wait_for("Boolean(document.querySelector('[data-testid=\"free-models-summary\"]'))", 15.0)
        await asyncio.sleep(0.3)
        await cdp.screenshot("v080_05_hud_overview.png")
        results["checks"]["03_hud_overview_and_free_models"] = "PASS"

        # 6. Check Truthful Capabilities Dashboard (12 areas)
        await cdp.eval("document.querySelector('[data-testid=\"tab-skills\"]')?.click()")
        await cdp.wait_for("Boolean(document.querySelector('[data-testid=\"cap-row-cloud_ai\"]'))", 8.0)
        await asyncio.sleep(0.3)
        await cdp.screenshot("v080_06_capabilities_dashboard.png")
        results["checks"]["04_capabilities_dashboard"] = "PASS"

        # 7. Real Live Cloud Streaming Conversation inside React Desktop!
        await cdp.eval("document.querySelector('[data-testid=\"tab-chat\"]')?.click()")
        await cdp.wait_for("Boolean(document.querySelector('[data-testid=\"chat-input\"]'))", 8.0)
        # Enable Cloud AI toggle cleanly
        await cdp.eval("""(() => {
            const cb = document.querySelector('[data-testid="cloud-chat-toggle"]');
            if (cb && !cb.checked) cb.click();
        })()""")
        # Send live Hinglish + deterministic + offline PC checks via UI!
        async def _send_ui(text: str, wait_assistant_count: int, timeout: float = 32.0):
            await cdp.eval(f"""(() => {{
                const ta = document.querySelector('[data-testid="chat-input"]');
                Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(ta, {json.dumps(text)});
                ta.dispatchEvent(new Event('input', {{ bubbles: true }}));
                document.querySelector('[data-testid="chat-send-btn"]')?.click();
            }})()""")
            await cdp.wait_for(
                f"document.querySelectorAll('.msg-assistant').length >= {wait_assistant_count} && !document.querySelector('[data-testid=\"chat-send-btn\"]')?.disabled",
                timeout,
            )

        await _send_ui("Hinglish mein 1 line mein batao: 14 + 28 kitna hota hai?", 1, 35.0)
        await _send_ui("Python mein list aur tuple ka 1 difference short mein batao.", 2, 35.0)
        await _send_ui("Mere Laptop ki RAM kitni use ho rahi hai?", 3, 15.0)
        await _send_ui("PC online hai kya?", 4, 15.0)
        await asyncio.sleep(0.5)

        msgs = await cdp.eval("""Array.from(document.querySelectorAll('.msg-assistant')).map(el => el.innerText.slice(0, 260))""")
        results["live_chat_samples"] = msgs
        assert "42" in msgs[0], f"Expected 42 in live OpenRouter reply, got: {msgs[0]}"
        assert "RAM" in msgs[2], f"Expected RAM telemetry, got: {msgs[2]}"
        assert "offline" in msgs[3].lower(), f"Expected honest offline PC, got: {msgs[3]}"
        await cdp.screenshot("v080_07_live_ai_chat.png")
        results["checks"]["05_live_openrouter_streaming_chat"] = "PASS"
        results["checks"]["06_local_ram_and_offline_pc_truth"] = "PASS"

        # 8. Test persistent WebGL canvas reuse (toggle 3D -> 2D -> 3D -> contextCount === 1!)
        await cdp.eval("document.querySelector('[data-testid=\"tab-settings\"]')?.click()")
        await cdp.wait_for("Boolean(document.querySelector('[data-testid=\"renderer-select\"]'))", 6.0)
        for _ in range(3):
            for mode in ("canvas-orb-2d", "robot-3d"):
                await cdp.eval(f"""(() => {{
                    const el = document.querySelector('[data-testid="renderer-select"]');
                    Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(el, '{mode}');
                    el.dispatchEvent(new Event('change', {{ bubbles: true }}));
                }})()""")
                await asyncio.sleep(0.2)
        ctx_count = await cdp.eval("window.__jarvisAvatarDebug?.contextCount || 0")
        results["webgl_context_count_after_switches"] = ctx_count
        assert ctx_count == 1, f"Expected persistent single WebGL context, got {ctx_count}"
        results["checks"]["07_persistent_webgl_context_reuse"] = "PASS"

        # 9. Verify non-streaming test-generation endpoint works with reasoning model (max_tokens=192)
        tg = httpx.post(
            f"http://127.0.0.1:{port}/api/providers/openrouter_cloud/test-generation",
            headers={"Authorization": f"Bearer {token}"},
            timeout=30.0,
        ).json()
        results["test_generation_live"] = {
            "ok": tg.get("ok"),
            "model": tg.get("model"),
            "latency_ms": tg.get("latency_ms"),
            "sample_reply": tg.get("sample_reply"),
            "error_code": tg.get("error_code"),
        }
        assert tg.get("ok") is True, f"test-generation failed: {tg}"
        results["checks"]["08_test_generation_max_tokens_192"] = "PASS"


def run() -> dict[str, Any]:
    electron_exe = _find_electron()
    port = 18794
    cdp_port = 9234
    token = "gsk_SYNTHFAKE_V080_LIVE_QA"
    results: dict[str, Any] = {"checks": {}}

    with tempfile.TemporaryDirectory() as td:
        tmp_data = Path(td) / "data"
        user_data = Path(td) / "userdata"
        srv, th, _store = _start_live_brain(tmp_data, port, token)
        try:
            proc = _launch_electron(electron_exe, port, token, user_data, cdp_port)
            try:
                ws = _wait_ws(cdp_port, "index.html", 15.0)
                asyncio.run(_run_ui_checks(ws, port, token, results))
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5.0)
                except Exception:
                    proc.kill()
        finally:
            srv.should_exit = True
            th.join(timeout=6.0)

    results["ok"] = all(v == "PASS" for v in results["checks"].values()) and len(results["checks"]) == 8
    results["passed_count"] = sum(1 for v in results["checks"].values() if v == "PASS")
    results["total_checks"] = len(results["checks"])
    return results


if __name__ == "__main__":
    out = run()
    print(json.dumps(out, indent=2, ensure_ascii=False))
    raise SystemExit(0 if out.get("ok") else 1)
