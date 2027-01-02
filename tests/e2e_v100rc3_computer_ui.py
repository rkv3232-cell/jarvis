"""Phase 09B (v1.0.0-rc3) Real Electron Computer Control & Screen Vision Panel E2E + Screenshots."""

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
SHOTS_DIR = REPO_ROOT / "docs" / "DESKTOP_SCREENSHOTS"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.api import create_app


def _start_brain(app: Any, port: int):
    cfg = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    srv = uvicorn.Server(cfg)
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    end = time.monotonic() + 10.0
    while time.monotonic() < end:
        try:
            if httpx.get(f"http://127.0.0.1:{port}/health", timeout=1.5).status_code == 200:
                return srv, th
        except Exception:
            pass
        time.sleep(0.1)
    raise RuntimeError("Brain failed")


def _wait_ws(cdp_port: int) -> str:
    end = time.monotonic() + 18.0
    while time.monotonic() < end:
        try:
            tabs = httpx.get(f"http://127.0.0.1:{cdp_port}/json", timeout=2.0).json()
            for t in tabs:
                if t.get("type") == "page" and "index.html" in t.get("url", ""):
                    return str(t["webSocketDebuggerUrl"])
        except Exception:
            pass
        time.sleep(0.25)
    raise RuntimeError("CDP not found")


class _CDP:
    def __init__(self, ws_url: str):
        self.ws_url = ws_url
        self.ws: Any = None
        self.nid = 0

    async def __aenter__(self):
        self.ws = await websockets.connect(self.ws_url, max_size=20_000_000)
        return self

    async def __aexit__(self, *a):
        if self.ws:
            await self.ws.close()

    async def send(self, method: str, params: dict | None = None) -> dict:
        self.nid += 1
        cid = self.nid
        await self.ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(await self.ws.recv())
            if msg.get("id") == cid:
                return msg.get("result", {})

    async def eval(self, expr: str) -> Any:
        r = await self.send("Runtime.evaluate", {"expression": expr, "awaitPromise": True, "returnByValue": True})
        return r.get("result", {}).get("value")

    async def wait_for(self, expr: str, timeout: float = 25.0) -> None:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if await self.eval(f"Boolean({expr})"):
                return
            await asyncio.sleep(0.1)
        raise TimeoutError(f"Timeout: {expr}")

    async def screenshot(self, filename: str) -> None:
        SHOTS_DIR.mkdir(parents=True, exist_ok=True)
        res = await self.send("Page.captureScreenshot", {"format": "png"})
        (SHOTS_DIR / filename).write_bytes(base64.b64decode(res["data"]))


def run() -> dict[str, Any]:
    checks: dict[str, str] = {}
    metrics: dict[str, Any] = {}
    token = "TOK_SYNTH_P09B_UI"
    with tempfile.TemporaryDirectory() as td:
        app = create_app(repo_root=REPO_ROOT, data_dir=Path(td) / "d", auth_token=token, register_local_device=True, enable_scheduler_worker=False)
        srv, th = _start_brain(app, 18802)
        try:
            env = os.environ.copy()
            env["JARVIS_BRAIN_URL"] = "http://127.0.0.1:18802"
            env["JARVIS_CORE_TOKEN"] = token
            env["JARVIS_QA_MODE"] = "1"
            proc = subprocess.Popen(
                [str(DESKTOP_DIR / "node_modules" / "electron" / "dist" / "electron.exe"), f"--user-data-dir={Path(td)/'u'}", "--remote-debugging-port=9242", "--disable-backgrounding-occluded-windows", str(DESKTOP_DIR)],
                cwd=str(DESKTOP_DIR), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            try:
                ws_url = _wait_ws(9242)

                async def _go():
                    async with _CDP(ws_url) as cdp:
                        await cdp.send("Page.bringToFront")
                        await cdp.wait_for("document.querySelector('[data-testid=\"conn-badge\"]')?.textContent.includes('ONLINE v1.0.0-rc4')", 15.0)
                        await cdp.wait_for("window.__jarvisAvatarDebug?.webglReady === true", 15.0)
                        await asyncio.sleep(1.5)

                        await cdp.eval("document.querySelector('[data-testid=\"tab-control\"]')?.click()")
                        await cdp.wait_for("Boolean(document.querySelector('[data-testid=\"computer-control-panel\"]'))", 10.0)
                        await asyncio.sleep(0.4)
                        vs = await cdp.eval("document.querySelector('[data-testid=\"cu-vision-status\"]')?.textContent || ''")
                        osk = await cdp.eval("document.querySelector('[data-testid=\"cu-opensky-status\"]')?.textContent || ''")
                        assert "BLOCKED" in vs and "TEMPLATE_ONLY" in osk
                        await cdp.screenshot("v100rc3_01_computer_panel.png")
                        checks["01_computer_panel_and_safety_locks"] = "PASS"

                        # Click Workflow A (Real external Win32 QA editor -> save -> SHA-256 verify)
                        await cdp.eval("document.querySelector('[data-testid=\"wf-a-btn\"]')?.click()")
                        await cdp.wait_for("document.querySelector('[data-testid=\"cu-workflow-result\"]')?.textContent.includes('workflow_a_editor')", 20.0)
                        txt_a = await cdp.eval("document.querySelector('[data-testid=\"cu-workflow-result\"]')?.textContent || ''")
                        assert "COMPLETED" in txt_a and "passed=true" in txt_a
                        await cdp.screenshot("v100rc3_02_workflow_a_evidence.png")
                        checks["02_workflow_a_ui_verified"] = "PASS"

                        # Click Workflow C (Real isolated Playwright browser QA site)
                        await cdp.eval("document.querySelector('[data-testid=\"wf-c-btn\"]')?.click()")
                        await cdp.wait_for("document.querySelector('[data-testid=\"cu-workflow-result\"]')?.textContent.includes('workflow_c_browser')", 25.0)
                        txt_c = await cdp.eval("document.querySelector('[data-testid=\"cu-workflow-result\"]')?.textContent || ''")
                        assert "COMPLETED" in txt_c and "passed=true" in txt_c
                        await cdp.screenshot("v100rc3_03_workflow_c_browser.png")
                        checks["03_workflow_c_browser_ui_verified"] = "PASS"

                        # Click Workflow D (Real one-shot QA window capture + diff + discard)
                        await cdp.eval("document.querySelector('[data-testid=\"wf-d-btn\"]')?.click()")
                        await cdp.wait_for("document.querySelector('[data-testid=\"cu-workflow-result\"]')?.textContent.includes('workflow_d_screen')", 20.0)
                        txt_d = await cdp.eval("document.querySelector('[data-testid=\"cu-workflow-result\"]')?.textContent || ''")
                        assert "COMPLETED" in txt_d and "passed=true" in txt_d
                        checks["04_workflow_d_screen_ui_verified"] = "PASS"

                        # Click Cancel All
                        await cdp.eval("document.querySelector('[data-testid=\"cu-cancel-btn\"]')?.click()")
                        await asyncio.sleep(0.25)
                        nt = await cdp.eval("document.querySelector('[data-testid=\"cu-notice\"]')?.textContent || ''")
                        assert "Cancel signal sent" in nt
                        metrics["cancel_notice"] = nt
                        checks["05_cancel_all_ui"] = "PASS"

                asyncio.run(_go())
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
        finally:
            srv.should_exit = True
            th.join(timeout=5)

    out = {"ok": all(v == "PASS" for v in checks.values()), "checks": checks, "metrics": metrics}
    print(json.dumps(out, indent=2))
    if not out["ok"]:
        sys.exit(1)
    return out


if __name__ == "__main__":
    run()
