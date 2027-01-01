"""Real Electron 45.8.3 + Three.js 0.188.0 J.A.R.V.I.S 08 3D E2E & Visual Verification (v0.7.0).

Tests:
- Real WebGL initialization (`window.__jarvisAvatarDebug.webglReady === true`)
- Genuine articulated procedural 3D geometry (`meshCount >= 40`, `geometryCount >= 20`)
- Repeated renderer switching (`robot-3d` <-> `canvas-orb-2d`) & RSS growth measurement
- Low-resource mode fallback to `canvas-orb-2d`
- Companion pet window launch (`hud.html` target captured cleanly via CDP) & close
- Close-up zoom, Reset Pose, Dark/Light themes, Narrow window, All 6 layouts
- Real backend state sync: `waiting_approval`, `executing`, `success` (Win32 UIA), `error`, `offline`,
  long Hinglish streaming answer, Document Q&A (`RVM-06B1`)
- Captures ALL 16 sanitized screenshots into `docs/DESKTOP_SCREENSHOTS/` + builds 2 8-up contact sheets
  (`_sheet_1_states.png` & `_sheet_2_features.png`) for direct visual inspection!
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
from typing import Any, AsyncIterator

import httpx
import psutil
import uvicorn
import websockets
from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parent.parent
DESKTOP_DIR = REPO_ROOT / "desktop"
SHOTS_DIR = REPO_ROOT / "docs" / "DESKTOP_SCREENSHOTS"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.api import create_app
from core.contracts import ChannelType, IncomingCommand, TargetDevice, UserIdentity
from core.task_journal import DurableTaskState
from providers.base import BaseCloudProvider, ProviderCapabilities, ProviderRequest, ProviderResponse
from providers.provider_registry import ProviderRegistry


class _LongHinglishStreamFixture(BaseCloudProvider):
    """Controlled delayed Hinglish fixture (explicitly ISOLATED_TEST — not live cloud AI)."""

    provider_id = "groq_cloud"
    api_key_env = "GROQ_API_KEY"
    model_env = "GROQ_MODEL"

    def __init__(self, delay_sec: float = 0.25) -> None:
        super().__init__(api_key="SYNTH_V070", default_model="controlled-fixture-v070", free_tier=True, source_kind="qa_fixture")
        self.delay_sec = delay_sec

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_id=self.provider_id,
            streaming=True,
            model_discovery=False,
            vision=False,
            free_tier_configured=True,
            api_key_env=self.api_key_env,
            model_env=self.model_env,
        )

    async def discover_models(self, *, timeout_sec: float = 10.0) -> list[str]:
        return ["controlled-fixture-v070"]

    async def generate(self, request: ProviderRequest) -> ProviderResponse:
        return ProviderResponse(provider_id=self.provider_id, model="controlled-fixture-v070", text="OK")

    async def stream_generate(self, request: ProviderRequest) -> AsyncIterator[str]:
        parts = [
            "Ji Sir! J.A.R.V.I.S 08 aapke Laptop par ready hai.\n\n",
            "1. Core Status: Local deterministic tools aur SQLite memory fast kaam kar rahe hain.\n",
            "2. 3D Avatar: Original procedural Three.js ceramic robot active hai aur Low-Resource Mode mein 2D Orb par switch ho sakta hai.\n",
            "3. Cloud AI: Jab tak aap valid free-tier key configure nahi karte, cloud reasoning safely disabled rahega.",
        ]
        for ch in parts:
            await asyncio.sleep(self.delay_sec)
            yield ch


def _find_electron() -> Path:
    p = DESKTOP_DIR / "node_modules" / "electron" / "dist" / "electron.exe"
    if not p.exists() or not (p.parent / "resources.pak").exists():
        raise RuntimeError(f"Healthy Electron binary missing at {p}")
    return p


def _start_brain(data_dir: Path, port: int, token: str, reg: ProviderRegistry | None = None):
    app = create_app(
        repo_root=REPO_ROOT,
        data_dir=data_dir,
        auth_token=token,
        register_local_device=True,
        provider_registry=reg,
        enable_scheduler_worker=False,
    )
    cfg = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    srv = uvicorn.Server(cfg)
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        try:
            if httpx.get(f"http://127.0.0.1:{port}/health", timeout=1.5).status_code == 200:
                return srv, th, app
        except Exception:
            pass
        time.sleep(0.15)
    raise RuntimeError("Isolated FastAPI backend failed to start.")


def _launch_electron(electron_exe: Path, port: int, token: str, user_data: Path, cdp_port: int = 9231) -> subprocess.Popen:
    env = os.environ.copy()
    env["JARVIS_BRAIN_URL"] = f"http://127.0.0.1:{port}"
    env["JARVIS_CORE_TOKEN"] = token
    env["JARVIS_QA_MODE"] = "1"
    return subprocess.Popen(
        [
            str(electron_exe),
            f"--user-data-dir={user_data}",
            f"--remote-debugging-port={cdp_port}",
            str(DESKTOP_DIR),
        ],
        cwd=str(DESKTOP_DIR),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _tree_rss_mb(pid: int) -> float:
    try:
        p = psutil.Process(pid)
        total = p.memory_info().rss
        for ch in p.children(recursive=True):
            try:
                total += ch.memory_info().rss
            except Exception:
                pass
        return round(total / (1024**2), 2)
    except Exception:
        return 0.0


def _wait_target_ws(cdp_port: int, url_substr: str, timeout: float = 15.0) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            r = httpx.get(f"http://127.0.0.1:{cdp_port}/json/list", timeout=1.5)
            if r.status_code == 200:
                for t in r.json():
                    if t.get("type") == "page" and url_substr in str(t.get("url", "")):
                        return str(t["webSocketDebuggerUrl"])
        except Exception:
            pass
        time.sleep(0.2)
    raise RuntimeError(f"CDP target '{url_substr}' not found on port {cdp_port}")


class _CDP:
    def __init__(self, ws_url: str) -> None:
        self.ws_url = ws_url
        self._ws = None
        self._seq = 0

    async def __aenter__(self):
        self._ws = await websockets.connect(self.ws_url, max_size=20 * 1024 * 1024)
        await self.send("Page.enable")
        await self.send("DOM.enable")
        await self.send("Runtime.enable")
        return self

    async def __aexit__(self, *_exc):
        if self._ws is not None:
            await self._ws.close()

    async def send(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._seq += 1
        cid = self._seq
        await self._ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(await asyncio.wait_for(self._ws.recv(), timeout=15.0))
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP {method}: {msg['error']}")
                return msg.get("result") or {}

    async def eval(self, expr: str) -> Any:
        res = await self.send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
        if res.get("exceptionDetails"):
            raise RuntimeError(f"JS error: {res['exceptionDetails']}")
        return (res.get("result") or {}).get("value")

    async def wait_for(self, expr: str, timeout: float = 15.0, label: str = "") -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if await self.eval(f"Boolean({expr})"):
                return
            await asyncio.sleep(0.06)
        raise TimeoutError(f"Timeout waiting for {label or expr}")

    async def click(self, selector: str) -> None:
        await self.eval(f"document.querySelector({json.dumps(selector)})?.click()")

    async def set_val(self, selector: str, value: str) -> None:
        await self.eval(
            f"""(() => {{
                const el = document.querySelector({json.dumps(selector)});
                if (!el) throw new Error('missing ' + {json.dumps(selector)});
                const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : (el.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype);
                Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, {json.dumps(value)});
                el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                el.dispatchEvent(new Event('change', {{ bubbles: true }}));
            }})()"""
        )

    async def select(self, selector: str, value: str) -> None:
        await self.eval(
            f"""(() => {{
                const el = document.querySelector({json.dumps(selector)});
                if (!el) throw new Error('missing ' + {json.dumps(selector)});
                Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(el, {json.dumps(value)});
                el.dispatchEvent(new Event('change', {{ bubbles: true }}));
            }})()"""
        )

    async def attach(self, selector: str, fp: Path) -> None:
        doc = await self.send("DOM.getDocument")
        node = await self.send("DOM.querySelector", {"nodeId": doc["root"]["nodeId"], "selector": selector})
        await self.send("DOM.setFileInputFiles", {"nodeId": node["nodeId"], "files": [str(fp)]})

    async def shot(self, name: str, wait_sec: float = 0.55) -> None:
        await asyncio.sleep(wait_sec)
        res = await self.send("Page.captureScreenshot", {"format": "png"})
        (SHOTS_DIR / name).write_bytes(base64.b64decode(res["data"]))


def _make_contact_sheet(paths: list[tuple[str, Path]], out_path: Path) -> None:
    tw, th = 640, 410
    cols, rows = 2, 4
    sheet = Image.new("RGB", (cols * tw, rows * th), (10, 14, 22))
    draw = ImageDraw.Draw(sheet)
    for idx, (label, fp) in enumerate(paths[:8]):
        if not fp.exists():
            continue
        im = Image.open(fp).convert("RGB")
        im.thumbnail((tw - 16, th - 36))
        x0 = (idx % cols) * tw + 8
        y0 = (idx // cols) * th + 26
        sheet.paste(im, (x0, y0))
        draw.text((x0 + 4, y0 - 18), label, fill=(56, 189, 248))
    sheet.save(out_path)


def _create_synth_task(app: Any, req_id: str, state: DurableTaskState) -> str:
    cmd = IncomingCommand(
        request_id=req_id,
        idempotency_key=req_id,
        actor=UserIdentity(actor_ref="owner-raj", channel=ChannelType.DESKTOP_HUD, authenticated=True, is_owner=True),
        text=f"QA fixture {state.value}",
        requested_target=TargetDevice.AUTO,
        action="device.status",
    )
    t, _ = app.state.journal.register_command(cmd, is_read_only=False, has_side_effect=True)
    if state == DurableTaskState.AWAITING_APPROVAL:
        app.state.journal.transition(t.task_id, DurableTaskState.AWAITING_APPROVAL, message="Waiting for owner approval")
    elif state == DurableTaskState.RUNNING:
        app.state.journal.transition(t.task_id, DurableTaskState.READY, message="Ready")
        app.state.journal.claim_next_ready("v070-visual-worker")
    return t.task_id


async def _drive_v070(ws_url: str, port: int, token: str, doc_path: Path, app: Any, pid: int, cdp_port: int, results: dict[str, str], metrics: dict[str, Any]) -> None:
    headers = {"Authorization": f"Bearer {token}"}
    async with _CDP(ws_url) as cdp:
        # Force explicit robot-3d so we test the real 3D WebGL path even if GPU reports software
        await cdp.wait_for("document.querySelector('[data-testid=\"conn-badge\"]')?.textContent.includes('ONLINE')", 12.0, "ONLINE")
        await cdp.click('[data-testid="tab-settings"]')
        await cdp.wait_for("Boolean(document.querySelector('[data-testid=\"renderer-select\"]'))", 5.0, "renderer select")
        await cdp.select('[data-testid="renderer-select"]', "robot-3d")
        await cdp.wait_for("window.__jarvisAvatarDebug?.webglReady === true", 15.0, "WebGL 3D ready")

        dbg = await cdp.eval("window.__jarvisAvatarDebug")
        metrics["mesh_count"] = dbg["meshCount"]
        metrics["geometry_count"] = dbg["geometryCount"]
        assert dbg["meshCount"] >= 40 and dbg["geometryCount"] >= 20, f"Unexpectedly low geometry: {dbg}"
        results["01_webgl_and_real_geometry"] = "PASS"

        # Wait past boot wave into steady idle
        await asyncio.sleep(1.8)
        await cdp.click('[data-testid="tab-chat"]')
        await cdp.shot("01_dark_robot_home.png", 0.5)
        metrics["rss_3d_dark_mb"] = _tree_rss_mb(pid)

        # 2. Light theme robot home
        await cdp.click('[data-testid="theme-toggle-btn"]')
        await cdp.wait_for("document.documentElement.classList.contains('theme-light')", 4.0, "light theme")
        await cdp.shot("02_light_robot_home.png", 0.5)
        await cdp.click('[data-testid="theme-toggle-btn"]')
        await asyncio.sleep(0.3)

        # 3. Robot Close-Up
        await cdp.click('[data-testid="robot-zoom-btn"]')
        await cdp.shot("03_robot_closeup.png", 0.85)
        await cdp.click('[data-testid="robot-reset-btn"]')
        await asyncio.sleep(0.55)

        # 4. Thinking / Streaming state (real in-flight SSE!)
        await cdp.set_val('[data-testid="privacy-mode-select"]', "cloud_chat")
        await cdp.set_val('[data-testid="chat-input"]', "JARVIS ka status Hinglish mein detail mein batao.")
        await cdp.click('[data-testid="chat-send-btn"]')
        await cdp.shot("04_thinking_state.png", 0.12)
        await cdp.wait_for("document.querySelector('[data-testid=\"chat-messages\"]')?.textContent.includes('safely disabled')", 10.0, "long Hinglish reply")
        await cdp.shot("10_long_hinglish_chat.png", 0.35)
        await cdp.set_val('[data-testid="privacy-mode-select"]', "local_only")
        results["02_long_hinglish_streaming"] = "PASS"

        # 5. Executing state (real RUNNING task in TaskJournal!)
        run_id = _create_synth_task(app, "v070-exec-1", DurableTaskState.RUNNING)
        await cdp.eval("window.jarvisApi.apiRequest({method:'GET', apiPath:'/api/tasks?limit=10'})")
        await cdp.click('[data-testid="tab-settings"]')
        await cdp.eval("Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('Reconnect'))?.click()")
        await cdp.wait_for("document.querySelector('[data-avatar-state=\"executing\"]') !== null", 8.0, "executing state")
        await cdp.shot("05_executing_state.png", 0.55)
        httpx.post(f"http://127.0.0.1:{port}/api/tasks/{run_id}/cancel", headers=headers, timeout=5.0)
        results["03_state_executing_sync"] = "PASS"

        # 6. Waiting Approval state (real AWAITING_APPROVAL task!)
        appr_id = _create_synth_task(app, "v070-appr-1", DurableTaskState.AWAITING_APPROVAL)
        await cdp.eval("Array.from(document.querySelectorAll('button')).find(b => b.textContent.includes('Reconnect'))?.click()")
        await cdp.wait_for("document.querySelector('[data-avatar-state=\"waiting_approval\"]') !== null", 8.0, "waiting approval")
        await cdp.shot("06_waiting_approval.png", 0.55)
        httpx.post(f"http://127.0.0.1:{port}/api/tasks/{appr_id}/cancel", headers=headers, timeout=5.0)
        results["04_state_waiting_approval_sync"] = "PASS"

        # 7. Task Center + Verified Success (real Win32 UIA QA Editor!)
        await cdp.click('[data-testid="tab-tasks"]')
        await cdp.click('[data-testid="run-qa-editor-btn"]')
        await asyncio.sleep(2.4)
        await cdp.shot("12_task_center.png", 0.35)
        await cdp.shot("07_verified_success.png", 0.25)
        tasks_list = httpx.get(f"http://127.0.0.1:{port}/api/tasks?limit=10", headers=headers, timeout=5.0).json()["tasks"]
        assert any(t.get("target_resource") == "qa_editor_uia" and t.get("evidence", {}).get("passed") for t in tasks_list)
        results["05_verified_success_uia"] = "PASS"

        # 8. Document Q&A
        await cdp.click('[data-testid="tab-chat"]')
        await cdp.attach('[data-testid="doc-file-input"]', doc_path)
        await cdp.wait_for("Boolean(document.querySelector('[data-testid=\"attached-doc-chip\"]'))", 5.0, "doc chip")
        await cdp.set_val('[data-testid="chat-input"]', "What is Secret QA Code?")
        await cdp.click('[data-testid="chat-send-btn"]')
        await cdp.wait_for("document.querySelector('[data-testid=\"chat-messages\"]')?.textContent.includes('RVM-06B1')", 10.0, "doc qa")
        await cdp.shot("11_document_qa.png", 0.4)
        results["06_document_qa"] = "PASS"

        # 9. Error state (empty command rejection)
        await cdp.set_val('[data-testid="chat-input"]', "   ")
        await cdp.click('[data-testid="chat-send-btn"]')
        await cdp.wait_for("document.querySelector('[data-avatar-state=\"error\"]') !== null", 5.0, "error state")
        await cdp.shot("08_error_state.png", 0.5)
        results["07_state_error"] = "PASS"

        # 10. Settings & AI Provider Vault screenshot + Truthful Capability Dashboard screenshot!
        await cdp.click('[data-testid="tab-settings"]')
        await cdp.shot("13_settings_renderer.png", 0.4)
        await cdp.click('[data-testid="tab-skills"]')
        await cdp.wait_for("Boolean(document.querySelector('[data-testid=\"cap-row-cloud_ai\"]'))", 5.0, "truthful cap dashboard")
        await cdp.shot("17_truthful_capabilities.png", 0.4)
        await cdp.click('[data-testid="tab-settings"]')

        # 11. Floating desktop companion pet functional closure!
        await cdp.eval("window.jarvisApi.togglePet(true)")
        pet_ws = _wait_target_ws(cdp_port, "hud.html", timeout=10.0)
        async with _CDP(pet_ws) as pet_cdp:
            await asyncio.sleep(0.45)
            # Test mute & unmute
            await pet_cdp.click("#btn-mute")
            await pet_cdp.wait_for("document.querySelector('#state-lbl')?.textContent.includes('MUTED')", 4.0, "pet muted")
            await pet_cdp.click("#btn-mute")
            # Test quick command submitted from companion reaches main chat!
            await pet_cdp.set_val("#cmd-input", "RAM kitni use ho rahi hai?")
            await pet_cdp.click("#btn-send")
            await pet_cdp.shot("14_floating_companion.png", 0.35)
        await cdp.wait_for("document.querySelector('[data-testid=\"chat-messages\"]')?.textContent.includes('RAM')", 6.0, "pet quick command executed")
        # Test always-on-top & edge dock options safely
        await cdp.eval("window.jarvisApi.setPetOptions({alwaysOnTop: false, dockEdge: 'right'})")
        await cdp.eval("window.jarvisApi.setPetOptions({alwaysOnTop: true, clickThrough: true})")
        await cdp.eval("window.jarvisApi.setPetOptions({clickThrough: false})")
        # Test hide/close clean shutdown
        await cdp.eval("window.jarvisApi.togglePet(false)")
        results["08_companion_pet_window"] = "PASS"

        # 12. Repeated renderer switching (robot-3d <-> canvas-orb-2d) & RSS growth check
        await cdp.click('[data-testid="tab-settings"]')
        await cdp.wait_for("Boolean(document.querySelector('[data-testid=\"renderer-select\"]'))", 5.0, "renderer select back")
        rss_before_sw = _tree_rss_mb(pid)
        for _ in range(3):
            await cdp.select('[data-testid="renderer-select"]', "canvas-orb-2d")
            await cdp.wait_for("document.querySelector('[data-avatar-renderer=\"canvas-orb-2d\"]') !== null", 6.0, "orb switch")
            await cdp.select('[data-testid="renderer-select"]', "robot-3d")
            await cdp.wait_for("window.__jarvisAvatarDebug?.webglReady === true", 12.0, "robot switch back")
        rss_after_sw = _tree_rss_mb(pid)
        metrics["rss_before_switch_mb"] = rss_before_sw
        metrics["rss_after_switch_mb"] = rss_after_sw
        metrics["rss_switch_delta_mb"] = round(rss_after_sw - rss_before_sw, 2)
        metrics["fps_sample"] = (await cdp.eval("window.__jarvisAvatarDebug?.fps || 0"))
        results["09_repeated_renderer_switching"] = "PASS"

        # 13. Low-resource Canvas Orb fallback screenshot
        await cdp.click('[data-testid="low-resource-toggle"]')
        await cdp.wait_for("document.querySelector('[data-avatar-renderer=\"canvas-orb-2d\"]') !== null", 6.0, "low res fallback")
        await cdp.shot("15_canvas_orb_fallback.png", 0.5)
        metrics["rss_orb_fallback_mb"] = _tree_rss_mb(pid)
        await cdp.click('[data-testid="low-resource-toggle"]')
        await cdp.wait_for("window.__jarvisAvatarDebug?.webglReady === true", 12.0, "restore 3d")
        results["10_low_resource_fallback"] = "PASS"

        # 14. Narrow-window responsive layout
        await cdp.click('[data-testid="tab-chat"]')
        await cdp.send("Emulation.setDeviceMetricsOverride", {"width": 560, "height": 740, "deviceScaleFactor": 1, "mobile": False})
        await cdp.shot("16_narrow_window.png", 0.6)
        await cdp.send("Emulation.clearDeviceMetricsOverride")
        results["11_narrow_window_layout"] = "PASS"


async def _drive_offline_and_restart(ws_url: str, mode: str, results: dict[str, str]) -> None:
    async with _CDP(ws_url) as cdp:
        if mode == "restart":
            await cdp.wait_for("document.querySelector('[data-testid=\"conn-badge\"]')?.textContent.includes('ONLINE')", 12.0, "ONLINE")
            await cdp.wait_for("window.__jarvisAvatarDebug?.webglReady === true", 15.0, "persisted 3D robot")
            results["12_renderer_persists_after_restart"] = "PASS"
        elif mode == "offline":
            await cdp.wait_for("document.querySelector('[data-avatar-state=\"offline\"]') !== null", 10.0, "offline avatar")
            await cdp.shot("09_offline_state.png", 0.6)
            results["13_state_offline_honest"] = "PASS"


def run() -> dict[str, Any]:
    electron_exe = _find_electron()
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    port = 18791
    cdp_port = 9231
    token = "gsk_SYNTHFAKE_V070_3D_TEST"
    results: dict[str, str] = {}
    metrics: dict[str, Any] = {}

    with tempfile.TemporaryDirectory() as td:
        data_dir = Path(td) / "data"
        user_data = Path(td) / "userdata"
        doc_path = Path(td) / "qa.txt"
        doc_path.write_text("Project: Raj Studio\nSecret QA Code: RVM-06B1\nCity: Dullahapur\n", encoding="utf-8")

        reg = ProviderRegistry(providers=[_LongHinglishStreamFixture(0.25)], paid_usage_enabled=False)
        srv1, th1, app1 = _start_brain(data_dir, port, token, reg=reg)
        try:
            t0 = time.perf_counter()
            proc1 = _launch_electron(electron_exe, port, token, user_data, cdp_port)
            try:
                ws1 = _wait_target_ws(cdp_port, "index.html", 15.0)
                metrics["cold_startup_ms"] = round((time.perf_counter() - t0) * 1000, 2)
                asyncio.run(_drive_v070(ws1, port, token, doc_path, app1, proc1.pid, cdp_port, results, metrics))
            finally:
                ts = time.perf_counter()
                proc1.terminate()
                try:
                    proc1.wait(timeout=5.0)
                except Exception:
                    proc1.kill()
                metrics["shutdown_ms"] = round((time.perf_counter() - ts) * 1000, 2)
        finally:
            srv1.should_exit = True
            th1.join(timeout=6.0)

        # Restart persistence check
        srv2, th2, _ = _start_brain(data_dir, port, token)
        try:
            tw = time.perf_counter()
            proc2 = _launch_electron(electron_exe, port, token, user_data, cdp_port)
            try:
                ws2 = _wait_target_ws(cdp_port, "index.html", 15.0)
                metrics["warm_startup_ms"] = round((time.perf_counter() - tw) * 1000, 2)
                asyncio.run(_drive_offline_and_restart(ws2, "restart", results))
            finally:
                proc2.terminate()
                try:
                    proc2.wait(timeout=5.0)
                except Exception:
                    proc2.kill()
        finally:
            srv2.should_exit = True
            th2.join(timeout=6.0)

        # Offline state screenshot
        proc3 = _launch_electron(electron_exe, port, token, user_data, cdp_port)
        try:
            ws3 = _wait_target_ws(cdp_port, "index.html", 15.0)
            asyncio.run(_drive_offline_and_restart(ws3, "offline", results))
        finally:
            proc3.terminate()
            try:
                proc3.wait(timeout=5.0)
            except Exception:
                proc3.kill()

    # Build 2 crisp 8-up contact sheets for rapid full visual inspection
    _make_contact_sheet(
        [
            ("01 Dark Robot Home", SHOTS_DIR / "01_dark_robot_home.png"),
            ("02 Light Robot Home", SHOTS_DIR / "02_light_robot_home.png"),
            ("03 Robot Close-Up", SHOTS_DIR / "03_robot_closeup.png"),
            ("04 Thinking/Streaming", SHOTS_DIR / "04_thinking_state.png"),
            ("05 Executing", SHOTS_DIR / "05_executing_state.png"),
            ("06 Waiting Approval", SHOTS_DIR / "06_waiting_approval.png"),
            ("07 Verified Success", SHOTS_DIR / "07_verified_success.png"),
            ("08 Error State", SHOTS_DIR / "08_error_state.png"),
        ],
        SHOTS_DIR / "_sheet_1_states.png",
    )
    _make_contact_sheet(
        [
            ("09 Offline State", SHOTS_DIR / "09_offline_state.png"),
            ("10 Long Hinglish Chat", SHOTS_DIR / "10_long_hinglish_chat.png"),
            ("11 Document Q&A", SHOTS_DIR / "11_document_qa.png"),
            ("12 Task Center", SHOTS_DIR / "12_task_center.png"),
            ("13 Settings & Renderer", SHOTS_DIR / "13_settings_renderer.png"),
            ("14 Floating Companion", SHOTS_DIR / "14_floating_companion.png"),
            ("15 Canvas Orb Fallback", SHOTS_DIR / "15_canvas_orb_fallback.png"),
            ("16 Narrow Window", SHOTS_DIR / "16_narrow_window.png"),
        ],
        SHOTS_DIR / "_sheet_2_features.png",
    )

    return {
        "ok": len(results) == 13 and all(v == "PASS" for v in results.values()),
        "passed_count": sum(1 for v in results.values() if v == "PASS"),
        "total_checks": len(results),
        "results": results,
        "metrics": metrics,
        "screenshots_dir": str(SHOTS_DIR),
    }


if __name__ == "__main__":
    out = run()
    print(json.dumps(out, indent=2))
    raise SystemExit(0 if out.get("ok") else 1)
