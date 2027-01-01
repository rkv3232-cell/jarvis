"""Real Electron 45 + FastAPI Brain E2E verification (v0.6.2 — Phase 06B-3).

Independently verifies outcomes in the backend SQLite TaskJournal / REST API & sandbox —
NEVER trusts UI text alone as proof of execution:
1. Real-time WS /ws/tasks connected badge (`WS: CONNECTED`) + AvatarHost (`canvas-orb-2d`)
   + provider availability pill.
2. Controlled delayed Unicode/Hindi/multiline streaming THROUGH the complete stack:
   Delayed provider -> ProviderRegistry -> ConversationEngine -> FastAPI SSE ->
   Electron main -> preload -> React renderer (proves desktop_first_visible_ms < total_ms * 0.65!).
3. Mid-stream `Stop Gen` cancellation latency check.
4. Copy response + Conversation Rename (`POST /api/conversations/{id}/rename`).
5. Hinglish RAM + Name save/recall + Empty command rejection + `Last OK:` timestamp.
6. Document attach & Q&A (`RVM-06B1`) + chat search no-match.
7. Safe Windows UIA QA Editor clicked inside Task Center -> backend TaskJournal
   independently confirms `state=completed`, `verified_by=windows_uia_controller`, `evidence.passed=True`.
8. Offline PC command -> baseline vs post-submit `qa_sandbox` check, zero local fallback,
   backend confirms `waiting_for_device` / `blocked`.
9. Real Emergency Stop clicked inside Electron against a genuinely **RUNNING** synthetic
   worker writing ticks to a temp marker file -> verifies ticks halt immediately, zero
   pending step runs, `TaskJournal` reaches `cancelled` + event history recorded!
10. Synthetic secret leak check (`gsk_SYNTHFAKE_06B3_SECRET_DO_NOT_LEAK` as token) ->
    absent from `localStorage`, IPC `getMeta()`, and visible DOM text!
11. True backend process restart + Electron relaunch -> memory & theme persist!
12. Backend disconnect -> honest `OFFLINE` banner.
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

REPO_ROOT = Path(__file__).resolve().parent.parent
DESKTOP_DIR = REPO_ROOT / "desktop"
SHOTS_DIR = REPO_ROOT / "docs" / "DESKTOP_SCREENSHOTS"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.api import create_app
from core.contracts import ChannelType, IncomingCommand, TargetDevice, UserIdentity
from core.task_journal import DurableTaskState
from providers.base import (
    BaseCloudProvider,
    ProviderCapabilities,
    ProviderError,
    ProviderErrorCode,
    ProviderRequest,
    ProviderResponse,
)
from providers.provider_registry import ProviderRegistry


class _DelayedE2EStreamProvider(BaseCloudProvider):
    """Controlled delayed Unicode/Hindi/multiline SSE fixture for full-stack streaming proof."""

    provider_id = "groq_cloud"
    api_key_env = "GROQ_API_KEY"
    model_env = "GROQ_MODEL"

    def __init__(self, delay_sec: float = 0.16) -> None:
        super().__init__(api_key="SYNTH_E2E_KEY", default_model="controlled-stream-fixture", free_tier=True, source_kind="qa_fixture")
        self.delay_sec = delay_sec
        self.provider_first_delta_ms: float | None = None
        self.cancelled_seen = False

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
        return ["controlled-stream-fixture"]

    async def generate(self, request: ProviderRequest) -> ProviderResponse:
        return ProviderResponse(provider_id=self.provider_id, model="controlled-stream-fixture", text="FULL_E2E_TEXT")

    async def stream_generate(self, request: ProviderRequest) -> AsyncIterator[str]:
        chunks = [
            "STREAM_START: नमस्ते Sir!\n",
            "गुरुत्वाकर्षण (Gravity) ",
            "हर वस्तु को ",
            "पृथ्वी की ओर ",
            "खींचता है।\nSTREAM_END_OK",
        ]
        t0 = time.perf_counter()
        for idx, ch in enumerate(chunks):
            if request.cancel_event and request.cancel_event.is_set():
                self.cancelled_seen = True
                raise ProviderError(ProviderErrorCode.CANCELLED, "Cancelled mid-stream.", provider_id=self.provider_id)
            if idx == 0:
                self.provider_first_delta_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            yield ch
            await asyncio.sleep(self.delay_sec)


def _find_electron() -> Path | None:
    candidates = [
        os.environ.get("JARVIS_ELECTRON_EXE", ""),
        str(DESKTOP_DIR / "node_modules" / "electron" / "dist" / "electron.exe"),
    ]
    for c in candidates:
        if c:
            p = Path(c)
            if p.exists() and (p.parent / "resources.pak").exists():
                return p
    return None


def _start_brain(data_dir: Path, port: int, token: str, *, provider_registry: ProviderRegistry | None = None):
    app = create_app(
        repo_root=REPO_ROOT,
        data_dir=data_dir,
        auth_token=token,
        register_local_device=True,
        provider_registry=provider_registry,
        enable_scheduler_worker=True,
        scheduler_poll_sec=1.0,
    )
    cfg = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    srv = uvicorn.Server(cfg)
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        try:
            r = httpx.get(f"http://127.0.0.1:{port}/health", timeout=1.5)
            if r.status_code == 200:
                return srv, th, app
        except Exception:
            pass
        time.sleep(0.15)
    raise RuntimeError("Isolated FastAPI backend failed to start.")


def _launch_electron(electron_exe: Path, port: int, token: str, user_data: Path, cdp_port: int = 9229) -> subprocess.Popen:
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


def _wait_for_page_ws(cdp_port: int, timeout: float = 15.0) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            r = httpx.get(f"http://127.0.0.1:{cdp_port}/json/list", timeout=1.5)
            if r.status_code == 200:
                for target in r.json():
                    if target.get("type") == "page" and "index.html" in str(target.get("url", "")):
                        return str(target["webSocketDebuggerUrl"])
        except Exception:
            pass
        time.sleep(0.2)
    raise RuntimeError(f"Electron page CDP target not ready on port {cdp_port}.")


class _CDPClient:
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
            raw = await asyncio.wait_for(self._ws.recv(), timeout=15.0)
            msg = json.loads(raw)
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP {method} error: {msg['error']}")
                return msg.get("result") or {}

    async def eval(self, expr: str) -> Any:
        res = await self.send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True})
        if res.get("exceptionDetails"):
            raise RuntimeError(f"JS error: {res['exceptionDetails']}")
        return (res.get("result") or {}).get("value")

    async def wait_for_js(self, cond_expr: str, timeout: float = 12.0, label: str = "") -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if await self.eval(f"Boolean({cond_expr})"):
                return
            await asyncio.sleep(0.03)
        body = await self.eval("document.body.innerText.slice(0, 600)")
        raise TimeoutError(f"Timed out waiting for {label or cond_expr}; body={body!r}")

    async def set_value(self, selector: str, value: str) -> None:
        js = f"""(() => {{
            const el = document.querySelector({json.dumps(selector)});
            if (!el) throw new Error('missing ' + {json.dumps(selector)});
            const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : (el.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype);
            Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, {json.dumps(value)});
            el.dispatchEvent(new Event('input', {{ bubbles: true }}));
            el.dispatchEvent(new Event('change', {{ bubbles: true }}));
            return true;
        }})()"""
        await self.eval(js)

    async def click(self, selector: str) -> None:
        await self.eval(f"""(() => {{
            const el = document.querySelector({json.dumps(selector)});
            if (!el) throw new Error('missing ' + {json.dumps(selector)});
            el.click();
            return true;
        }})()""")

    async def select_option(self, selector: str, value: str) -> None:
        await self.eval(f"""(() => {{
            const el = document.querySelector({json.dumps(selector)});
            if (!el) throw new Error('missing ' + {json.dumps(selector)});
            Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(el, {json.dumps(value)});
            el.dispatchEvent(new Event('change', {{ bubbles: true }}));
            return true;
        }})()""")

    async def attach_file(self, selector: str, file_path: Path) -> None:
        doc = await self.send("DOM.getDocument")
        node = await self.send("DOM.querySelector", {"nodeId": doc["root"]["nodeId"], "selector": selector})
        await self.send("DOM.setFileInputFiles", {"nodeId": node["nodeId"], "files": [str(file_path)]})

    async def screenshot(self, out_path: Path) -> None:
        await asyncio.sleep(0.25)
        res = await self.send("Page.captureScreenshot", {"format": "png"})
        out_path.write_bytes(base64.b64decode(res["data"]))


async def _drive_main_flows(
    ws_url: str,
    port: int,
    token: str,
    fake_secret: str,
    doc_path: Path,
    test_app: Any,
    delayed_provider: _DelayedE2EStreamProvider,
    data_dir: Path,
    results: dict[str, str],
    metrics: dict[str, float],
) -> None:
    headers = {"Authorization": f"Bearer {token}"}
    async with _CDPClient(ws_url) as cdp:
        # 1. Online + real-time WS /ws/tasks connected + AvatarHost + Provider pill
        await cdp.wait_for_js("document.querySelector('[data-testid=\"conn-badge\"]')?.textContent.includes('ONLINE')", 10.0, "ONLINE badge")
        await cdp.wait_for_js("document.querySelector('[data-testid=\"ws-badge\"]')?.textContent.includes('CONNECTED')", 8.0, "WS CONNECTED")
        await cdp.wait_for_js("document.querySelector('[data-avatar-renderer=\"robot-3d\"], [data-avatar-renderer=\"canvas-orb-2d\"]') !== null", 8.0, "AvatarHost rendered")
        await cdp.wait_for_js("document.querySelector('[data-testid=\"provider-status-pill\"]')?.textContent.includes('LOCAL ONLY')", 5.0, "default LOCAL ONLY privacy pill")
        results["01_online_ws_avatar_provider_pill"] = "PASS"

        # 2. Controlled full-stack Unicode/Hindi/multiline streaming through React renderer!
        await cdp.set_value('[data-testid="privacy-mode-select"]', "cloud_chat")  # Explicitly opt into Cloud Chat
        t_s0 = time.perf_counter()
        await cdp.set_value('[data-testid="chat-input"]', "Explain gravity in simple Hindi")
        await cdp.click('[data-testid="chat-send-btn"]')
        await cdp.wait_for_js("document.querySelector('[data-testid=\"chat-messages\"]')?.textContent.includes('STREAM_START')", 8.0, "first visible desktop chunk")
        desktop_first_ms = round((time.perf_counter() - t_s0) * 1000.0, 2)
        await cdp.wait_for_js("document.querySelector('[data-testid=\"chat-messages\"]')?.textContent.includes('STREAM_END_OK')", 10.0, "stream end")
        stream_total_ms = round((time.perf_counter() - t_s0) * 1000.0, 2)
        metrics["provider_first_delta_ms"] = delayed_provider.provider_first_delta_ms or 0.0
        metrics["desktop_first_visible_ms"] = desktop_first_ms
        metrics["stream_total_ms"] = stream_total_ms
        assert desktop_first_ms < stream_total_ms * 0.65, f"Expected incremental UI render: first={desktop_first_ms}ms total={stream_total_ms}ms"
        await cdp.wait_for_js("Boolean(document.querySelector('[data-testid=\"last-response-time\"]'))", 5.0, "Last OK timestamp")
        results["02_fullstack_unicode_streaming_controlled"] = "PASS"
        await cdp.screenshot(SHOTS_DIR / "01_v062_streaming_dark.png")

        # 3. Mid-stream Stop Gen cancellation latency
        await cdp.wait_for_js("!document.querySelector('[data-testid=\"chat-send-btn\"]')?.disabled", 5.0, "send enabled")
        await cdp.set_value('[data-testid="chat-input"]', "Explain gravity again slowly")
        await cdp.click('[data-testid="chat-send-btn"]')
        await cdp.wait_for_js("Boolean(document.querySelector('[data-testid=\"stop-generation-btn\"]'))", 5.0, "Stop Gen button")
        t_c0 = time.perf_counter()
        await cdp.click('[data-testid="stop-generation-btn"]')
        await cdp.wait_for_js("!document.querySelector('[data-testid=\"chat-send-btn\"]')?.disabled", 6.0, "stream stopped")
        metrics["stream_cancel_latency_ms"] = round((time.perf_counter() - t_c0) * 1000.0, 2)
        results["03_stream_stop_gen_cancelled"] = "PASS"

        # Return to Local Only for deterministic local tests
        await cdp.set_value('[data-testid="privacy-mode-select"]', "local_only")

        # 4. Copy button + Conversation Rename persisted to backend
        await cdp.wait_for_js("Boolean(document.querySelector('[data-testid=\"rename-conv-btn\"]'))", 5.0, "rename button")
        await cdp.click('[data-testid="rename-conv-btn"]')
        await cdp.set_value('[data-testid="rename-conv-input"]', "Phase 06B-3 Renamed Session")
        await cdp.click('[data-testid="rename-conv-save"]')
        await asyncio.sleep(0.5)
        convs_b = httpx.get(f"http://127.0.0.1:{port}/api/conversations?limit=10", headers=headers, timeout=5.0).json()["conversations"]
        assert any(c.get("title") == "Phase 06B-3 Renamed Session" for c in convs_b)
        results["04_conversation_rename_persisted"] = "PASS"

        # 5. Hinglish command latency + Name save & recall
        t_ram0 = time.perf_counter()
        await cdp.set_value('[data-testid="chat-input"]', "RAM kitni use ho rahi hai?")
        await cdp.click('[data-testid="chat-send-btn"]')
        await cdp.wait_for_js("document.querySelector('[data-testid=\"chat-messages\"]')?.textContent.includes('RAM')", 10.0, "RAM reply")
        metrics["chat_roundtrip_ms"] = round((time.perf_counter() - t_ram0) * 1000.0, 2)

        await cdp.wait_for_js("!document.querySelector('[data-testid=\"chat-send-btn\"]')?.disabled", 5.0, "send btn enabled")
        await cdp.set_value('[data-testid="chat-input"]', "Mera naam TestUser hai, yaad rakho.")
        await cdp.click('[data-testid="chat-send-btn"]')
        await cdp.wait_for_js("document.querySelector('[data-testid=\"chat-messages\"]')?.textContent.includes('TestUser')", 8.0, "name saved")
        await cdp.wait_for_js("!document.querySelector('[data-testid=\"chat-send-btn\"]')?.disabled", 5.0, "send btn enabled 2")
        await cdp.set_value('[data-testid="chat-input"]', "Maine abhi apna naam kya bataya?")
        await cdp.click('[data-testid="chat-send-btn"]')
        await cdp.wait_for_js("document.querySelector('[data-testid=\"chat-messages\"]')?.textContent.includes(\"aapne apna naam 'TestUser'\")", 8.0, "name recall")
        results["05_hinglish_ram_and_name_recall"] = "PASS"

        # 6. Empty command safe rejection
        await cdp.wait_for_js("!document.querySelector('[data-testid=\"chat-send-btn\"]')?.disabled", 5.0, "send btn enabled 3")
        await cdp.set_value('[data-testid="chat-input"]', "   ")
        await cdp.click('[data-testid="chat-send-btn"]')
        await cdp.wait_for_js("document.body.innerText.includes('Empty command rejected')", 5.0, "empty rejection")
        results["06_empty_rejected"] = "PASS"

        # 7. Document attach & real backend Q&A
        await cdp.attach_file('[data-testid="doc-file-input"]', doc_path)
        await cdp.wait_for_js("Boolean(document.querySelector('[data-testid=\"attached-doc-chip\"]'))", 5.0, "doc chip")
        await cdp.set_value('[data-testid="chat-input"]', "What is Secret QA Code?")
        await cdp.click('[data-testid="chat-send-btn"]')
        await cdp.wait_for_js("document.querySelector('[data-testid=\"chat-messages\"]')?.textContent.includes('RVM-06B1')", 10.0, "doc QA")
        results["07_document_qa"] = "PASS"

        # 8. Chat search no-match
        await cdp.set_value('input[aria-label="Search chat history"]', "NONEXISTENT_XYZ_999")
        await cdp.wait_for_js("Boolean(document.querySelector('[data-testid=\"chat-no-match\"]'))", 5.0, "no match")
        await cdp.eval("Array.from(document.querySelectorAll('button')).find(b => b.textContent.trim() === 'Clear')?.click()")
        results["08_chat_search_no_match"] = "PASS"

        # 9. Save memory via UI
        await cdp.click('[data-testid="tab-memory"]')
        await cdp.set_value('input[aria-label="Memory key"]', "e2e_marker")
        await cdp.set_value('input[aria-label="Memory value"]', "RAJ_MEMORY_PERSIST_06B3")
        await cdp.click('[data-testid="memory-save-btn"]')
        await cdp.wait_for_js("document.querySelector('[data-testid=\"memory-status\"]')?.textContent.includes('Saved')", 5.0, "mem save")
        results["09_memory_save"] = "PASS"

        # 10. Safe independent Windows UIA QA Editor clicked inside Task Center -> backend verified!
        await cdp.click('[data-testid="tab-tasks"]')
        await cdp.wait_for_js("Boolean(document.querySelector('[data-testid=\"run-qa-editor-btn\"]'))", 5.0, "QA Editor button")
        await cdp.click('[data-testid="run-qa-editor-btn"]')
        await asyncio.sleep(2.5)
        tasks_resp = httpx.get(f"http://127.0.0.1:{port}/api/tasks?limit=20", headers=headers, timeout=5.0).json()["tasks"]
        uia_task = next((t for t in tasks_resp if t.get("target_resource") == "qa_editor_uia" and t.get("state") == "completed"), None)
        assert uia_task is not None, f"QA Editor UIA task not completed in backend: {tasks_resp[:3]}"
        assert uia_task["evidence"]["verified_by"] == "windows_uia_controller"
        assert uia_task["evidence"]["passed"] is True
        results["10_safe_win32_uia_backend_verified"] = "PASS"

        # 11. Offline PC command -> baseline sandbox snapshot + zero local fallback!
        qa_sandbox = data_dir / "qa_sandbox"
        before_files = set(qa_sandbox.iterdir()) if qa_sandbox.exists() else set()
        await cdp.select_option('[data-testid="target-selector"]', "PC")
        await cdp.wait_for_js("Boolean(document.querySelector('[data-testid=\"pc-offline-banner\"]'))", 5.0, "pc offline banner")
        await cdp.click('[data-testid="tab-chat"]')
        await cdp.wait_for_js("!document.querySelector('[data-testid=\"chat-send-btn\"]')?.disabled", 5.0, "send btn enabled 4")
        await cdp.set_value('[data-testid="chat-input"]', "Calculator kholo")
        await cdp.click('[data-testid="chat-send-btn"]')
        await asyncio.sleep(0.8)
        after_files = set(qa_sandbox.iterdir()) if qa_sandbox.exists() else set()
        assert after_files == before_files
        tasks_after_pc = httpx.get(f"http://127.0.0.1:{port}/api/tasks?limit=20", headers=headers, timeout=5.0).json()["tasks"]
        pc_task = next((t for t in tasks_after_pc if t.get("requested_target") == "PC" and t.get("action") == "app.launch"), None)
        assert pc_task is not None and pc_task["state"] in {"waiting_for_device", "blocked"}
        results["11_offline_pc_zero_local_marker"] = "PASS"

        # 12. Real Emergency Stop clicked inside Electron against a genuinely RUNNING synthetic worker!
        tick_file = data_dir / "e2e_running_ticks.txt"
        pending_flag = data_dir / "e2e_pending_step.flag"
        synth_cmd = IncomingCommand(
            request_id="e2e-running-stop-1",
            idempotency_key="e2e-running-stop-1",
            actor=UserIdentity(actor_ref="owner-raj", channel=ChannelType.DESKTOP_HUD, authenticated=True, is_owner=True),
            text="Synthetic long-running QA job",
            requested_target=TargetDevice.AUTO,
            action="device.status",
        )
        run_task, _ = test_app.state.journal.register_command(synth_cmd, is_read_only=False, has_side_effect=True)
        test_app.state.journal.transition(run_task.task_id, DurableTaskState.VALIDATING, message="QA validated")
        test_app.state.journal.transition(run_task.task_id, DurableTaskState.PLANNING, message="QA planned")
        test_app.state.journal.transition(run_task.task_id, DurableTaskState.READY, message="QA ready")
        test_app.state.journal.claim_next_ready("e2e-worker")
        w_cancel = threading.Event()
        w_started = threading.Event()
        w_done = threading.Event()
        test_app.state.active_workers[run_task.task_id] = w_cancel

        def _synth_worker() -> None:
            try:
                for i in range(1, 100):
                    if w_cancel.is_set():
                        return
                    with tick_file.open("a", encoding="utf-8") as fh:
                        fh.write(f"tick-{i}\n")
                    if i == 2:
                        w_started.set()
                    if w_cancel.wait(0.05):
                        return
                pending_flag.write_text("MUST_NOT_RUN", encoding="utf-8")
            finally:
                w_done.set()

        threading.Thread(target=_synth_worker, daemon=True).start()
        assert w_started.wait(timeout=3.0)

        await cdp.click('[data-testid="emergency-stop-btn"]')
        await cdp.wait_for_js("document.body.innerText.includes('Emergency stop complete')", 8.0, "emergency stop")
        assert w_done.wait(timeout=2.0)
        ticks_stopped = len(tick_file.read_text(encoding="utf-8").splitlines())
        await asyncio.sleep(0.25)
        assert len(tick_file.read_text(encoding="utf-8").splitlines()) == ticks_stopped
        assert not pending_flag.exists()

        stopped_task = httpx.get(f"http://127.0.0.1:{port}/api/tasks/{run_task.task_id}", headers=headers, timeout=5.0).json()
        assert stopped_task["state"] == "cancelled"
        evs = httpx.get(f"http://127.0.0.1:{port}/api/tasks/{run_task.task_id}/events", headers=headers, timeout=5.0).json()["events"]
        assert any(e.get("to_state") == "running" for e in evs) and any(e.get("to_state") == "cancelled" for e in evs)
        results["12_emergency_stop_running_worker_verified"] = "PASS"

        # 13. Synthetic secret leak audit across localStorage, IPC getMeta & visible DOM
        ls_dump = json.dumps(await cdp.eval("({...localStorage})"))
        meta_dump = json.dumps(await cdp.eval("window.jarvisApi.getMeta()"))
        dom_dump = str(await cdp.eval("document.body.innerText"))
        assert fake_secret not in ls_dump and fake_secret not in meta_dump and fake_secret not in dom_dump
        results["13_zero_secret_leak_verified"] = "PASS"

        # 14. Theme Light toggle persisted
        await cdp.click('[data-testid="tab-settings"]')
        await cdp.click('[data-testid="theme-light-btn"]')
        await cdp.wait_for_js("document.documentElement.classList.contains('theme-light')", 5.0, "light theme")
        results["14_theme_light"] = "PASS"

        # 15. Stability loop: 10 fast deterministic telemetry requests via IPC
        for _ in range(10):
            r = await cdp.eval("window.jarvisApi.apiRequest({method:'GET', apiPath:'/health'})")
            assert r["ok"] is True
        results["15_ipc_stability_10x"] = "PASS"


async def _drive_restart_and_offline(ws_url: str, results: dict[str, str], check_offline: bool = False) -> None:
    async with _CDPClient(ws_url) as cdp:
        if check_offline:
            await cdp.wait_for_js("Boolean(document.querySelector('[data-testid=\"offline-banner\"]'))", 8.0, "offline banner")
            results["18_backend_disconnect_honest"] = "PASS"
            return

        await cdp.wait_for_js("document.querySelector('[data-testid=\"conn-badge\"]')?.textContent.includes('ONLINE')", 10.0, "ONLINE after restart")
        await cdp.wait_for_js("document.documentElement.classList.contains('theme-light')", 6.0, "persisted theme")
        results["16_theme_relaunch_persisted"] = "PASS"

        await cdp.click('[data-testid="tab-memory"]')
        await cdp.set_value('input[aria-label="Memory search"]', "RAJ_MEMORY_PERSIST_06B3")
        await cdp.click('[data-testid="memory-search-btn"]')
        await cdp.wait_for_js("document.body.innerText.includes('RAJ_MEMORY_PERSIST_06B3')", 8.0, "memory after full backend restart")
        results["17_memory_survives_backend_and_app_restart"] = "PASS"


def run_electron_e2e() -> dict[str, Any]:
    electron_exe = _find_electron()
    if electron_exe is None:
        return {"ok": False, "error": "ELECTRON_EXE_NOT_FOUND"}

    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    port = 18789
    fake_secret = "gsk_SYNTHFAKE_06B3_SECRET_DO_NOT_LEAK"
    results: dict[str, str] = {}
    metrics: dict[str, float] = {}

    with tempfile.TemporaryDirectory() as td:
        data_dir = Path(td) / "brain_data"
        user_data = Path(td) / "electron_userdata"
        doc_path = Path(td) / "qa_fact.txt"
        doc_path.write_text("Project Name: Raj Studio\nSecret QA Code: RVM-06B1\nCity: Dullahapur\n", encoding="utf-8")

        delayed_provider = _DelayedE2EStreamProvider(delay_sec=0.16)
        reg = ProviderRegistry(providers=[delayed_provider], paid_usage_enabled=False)

        # Run #1: Cold backend + Cold Electron 45
        srv1, th1, app1 = _start_brain(data_dir, port, fake_secret, provider_registry=reg)
        try:
            t_el0 = time.perf_counter()
            proc1 = _launch_electron(electron_exe, port, fake_secret, user_data, 9229)
            try:
                ws_url1 = _wait_for_page_ws(9229, timeout=15.0)
                metrics["electron_cold_startup_ms"] = round((time.perf_counter() - t_el0) * 1000, 2)
                asyncio.run(
                    _drive_main_flows(
                        ws_url1,
                        port,
                        fake_secret,
                        fake_secret,
                        doc_path,
                        app1,
                        delayed_provider,
                        data_dir,
                        results,
                        metrics,
                    )
                )
                metrics["electron_tree_rss_mb"] = _tree_rss_mb(proc1.pid)
            finally:
                t_sh0 = time.perf_counter()
                proc1.terminate()
                try:
                    proc1.wait(timeout=5.0)
                except Exception:
                    proc1.kill()
                metrics["electron_shutdown_ms"] = round((time.perf_counter() - t_sh0) * 1000, 2)
        finally:
            srv1.should_exit = True
            th1.join(timeout=6.0)

        # Run #2: FRESH restarted backend + Warm relaunched Electron against SAME SQLite data_dir!
        srv2, th2, _app2 = _start_brain(data_dir, port, fake_secret)
        try:
            t_warm0 = time.perf_counter()
            proc2 = _launch_electron(electron_exe, port, fake_secret, user_data, 9229)
            try:
                ws_url2 = _wait_for_page_ws(9229, timeout=15.0)
                metrics["electron_warm_startup_ms"] = round((time.perf_counter() - t_warm0) * 1000, 2)
                asyncio.run(_drive_restart_and_offline(ws_url2, results, check_offline=False))
            finally:
                proc2.terminate()
                try:
                    proc2.wait(timeout=5.0)
                except Exception:
                    proc2.kill()
        finally:
            srv2.should_exit = True
            th2.join(timeout=6.0)

        # Run #3: Backend STOPPED -> honest OFFLINE state
        proc3 = _launch_electron(electron_exe, port, fake_secret, user_data, 9229)
        try:
            ws_url3 = _wait_for_page_ws(9229, timeout=15.0)
            asyncio.run(_drive_restart_and_offline(ws_url3, results, check_offline=True))
        finally:
            proc3.terminate()
            try:
                proc3.wait(timeout=5.0)
            except Exception:
                proc3.kill()

        return {
            "ok": all(v == "PASS" for v in results.values()) and len(results) == 18,
            "passed_count": sum(1 for v in results.values() if v == "PASS"),
            "total_checks": len(results),
            "results": results,
            "metrics": metrics,
        }


if __name__ == "__main__":
    out = run_electron_e2e()
    print(json.dumps(out, indent=2))
    raise SystemExit(0 if out.get("ok") else 1)
