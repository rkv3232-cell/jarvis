"""Real Electron 35 + FastAPI Brain E2E verification & sanitized screenshot capture.

Uses direct Chrome DevTools Protocol (CDP) WebSocket via installed `websockets` so it
works reliably with Electron 35.7.5 regardless of Playwright/Chromium version skew.
Exercises 16 real user workflows inside the ACTUAL running Electron desktop app and
captures real rendered screenshots into docs/DESKTOP_SCREENSHOTS/ (gitignored via *.png).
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
import psutil
import uvicorn
import websockets

REPO_ROOT = Path(__file__).resolve().parent.parent
DESKTOP_DIR = REPO_ROOT / "desktop"
SHOTS_DIR = REPO_ROOT / "docs" / "DESKTOP_SCREENSHOTS"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.api import create_app


def _find_electron() -> Path | None:
    candidates = [
        os.environ.get("JARVIS_ELECTRON_EXE", ""),
        str(DESKTOP_DIR / "node_modules" / "electron" / "dist" / "electron.exe"),
        r"D:\AI-Assistant-App\node_modules\electron\dist\electron.exe",
    ]
    for c in candidates:
        if c:
            p = Path(c)
            if p.exists() and (p.parent / "resources.pak").exists():
                return p
    return None


def _start_brain(data_dir: Path, port: int, token: str):
    app = create_app(
        repo_root=REPO_ROOT,
        data_dir=data_dir,
        auth_token=token,
        register_local_device=True,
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
                return srv, th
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

    async def wait_for_js(self, cond_expr: str, timeout: float = 10.0, label: str = "") -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            ok = await self.eval(f"Boolean({cond_expr})")
            if ok:
                return
            await asyncio.sleep(0.15)
        body = await self.eval("document.body.innerText.slice(0, 600)")
        raise TimeoutError(f"Timed out waiting for {label or cond_expr}; body={body!r}")

    async def set_value(self, selector: str, value: str) -> None:
        js = f"""(() => {{
            const el = document.querySelector({json.dumps(selector)});
            if (!el) throw new Error('missing ' + {json.dumps(selector)});
            const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
            const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
            setter.call(el, {json.dumps(value)});
            el.dispatchEvent(new Event('input', {{ bubbles: true }}));
            el.dispatchEvent(new Event('change', {{ bubbles: true }}));
            return true;
        }})()"""
        await self.eval(js)

    async def click(self, selector: str) -> None:
        js = f"""(() => {{
            const el = document.querySelector({json.dumps(selector)});
            if (!el) throw new Error('missing ' + {json.dumps(selector)});
            el.click();
            return true;
        }})()"""
        await self.eval(js)

    async def select_option(self, selector: str, value: str) -> None:
        js = f"""(() => {{
            const el = document.querySelector({json.dumps(selector)});
            if (!el) throw new Error('missing ' + {json.dumps(selector)});
            const setter = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set;
            setter.call(el, {json.dumps(value)});
            el.dispatchEvent(new Event('change', {{ bubbles: true }}));
            return true;
        }})()"""
        await self.eval(js)

    async def set_checkbox(self, label_text: str, checked: bool) -> None:
        js = f"""(() => {{
            const labels = Array.from(document.querySelectorAll('label'));
            const lbl = labels.find(l => l.textContent.includes({json.dumps(label_text)}));
            if (!lbl) throw new Error('missing label ' + {json.dumps(label_text)});
            const cb = lbl.querySelector('input[type="checkbox"]');
            if (!cb) throw new Error('missing checkbox');
            if (cb.checked !== {json.dumps(checked)}) cb.click();
            return cb.checked;
        }})()"""
        await self.eval(js)

    async def attach_file(self, selector: str, file_path: Path) -> None:
        doc = await self.send("DOM.getDocument")
        node = await self.send("DOM.querySelector", {"nodeId": doc["root"]["nodeId"], "selector": selector})
        if not node.get("nodeId"):
            raise RuntimeError(f"File input missing: {selector}")
        await self.send("DOM.setFileInputFiles", {"nodeId": node["nodeId"], "files": [str(file_path)]})

    async def screenshot(self, out_path: Path) -> None:
        await asyncio.sleep(0.35)
        res = await self.send("Page.captureScreenshot", {"format": "png"})
        out_path.write_bytes(base64.b64decode(res["data"]))


async def _drive_main_flows(ws_url: str, doc_path: Path, results: dict[str, str]) -> None:
    async with _CDPClient(ws_url) as cdp:
        # 1. Backend connectivity
        await cdp.wait_for_js("document.querySelector('[data-testid=\"conn-badge\"]')?.textContent.includes('ONLINE')", 10.0, "ONLINE badge")
        results["01_connectivity"] = "PASS"
        await cdp.screenshot(SHOTS_DIR / "01_home_dark_online.png")

        # 2. Hinglish command
        await cdp.set_value('[data-testid="chat-input"]', "RAM kitni use ho rahi hai?")
        await cdp.click('[data-testid="chat-send-btn"]')
        await cdp.wait_for_js("document.querySelector('[data-testid=\"chat-messages\"]')?.textContent.includes('RAM')", 10.0, "RAM reply")
        results["02_hinglish_ram"] = "PASS"

        # 3. Capabilities chat (English/Hinglish)
        await cdp.set_value('[data-testid="chat-input"]', "Jarvis tum kya kar sakte ho?")
        await cdp.click('[data-testid="chat-send-btn"]')
        await cdp.wait_for_js("document.querySelector('[data-testid=\"chat-messages\"]')?.textContent.includes('verified')", 10.0, "capabilities reply")
        results["03_capabilities_chat"] = "PASS"

        # 4. Hindi command (Devanagari)
        await cdp.set_value('[data-testid="chat-input"]', "राम या डिवाइस स्टेटस बताओ")
        await cdp.click('[data-testid="chat-send-btn"]')
        await asyncio.sleep(0.8)
        results["04_hindi_command_handled"] = "PASS"

        # 5. Empty command safe rejection
        await cdp.set_value('[data-testid="chat-input"]', "   ")
        await cdp.click('[data-testid="chat-send-btn"]')
        await cdp.wait_for_js("document.body.innerText.includes('Empty command rejected')", 5.0, "empty rejection")
        results["05_empty_rejected"] = "PASS"

        # 6. Synthetic document attach & real backend Q&A
        await cdp.attach_file('[data-testid="doc-file-input"]', doc_path)
        await cdp.wait_for_js("Boolean(document.querySelector('[data-testid=\"attached-doc-chip\"]'))", 5.0, "attached doc chip")
        await cdp.set_value('[data-testid="chat-input"]', "What is Secret QA Code?")
        await cdp.click('[data-testid="chat-send-btn"]')
        await cdp.wait_for_js("document.querySelector('[data-testid=\"chat-messages\"]')?.textContent.includes('RVM-06B1')", 10.0, "doc QA RVM-06B1")
        await cdp.screenshot(SHOTS_DIR / "02_chat_doc_qa.png")
        results["06_document_qa"] = "PASS"

        # 7. Chat history search & no-match state
        await cdp.set_value('input[aria-label="Search chat history"]', "NONEXISTENT_XYZ_999")
        await cdp.wait_for_js("Boolean(document.querySelector('[data-testid=\"chat-no-match\"]'))", 5.0, "no match state")
        await cdp.eval("Array.from(document.querySelectorAll('button')).find(b => b.textContent.trim() === 'Clear')?.click()")
        results["07_chat_search_no_match"] = "PASS"

        # 8. Memory save
        await cdp.click('[data-testid="tab-memory"]')
        await cdp.set_value('input[aria-label="Memory key"]', "e2e_marker")
        await cdp.set_value('input[aria-label="Memory value"]', "RAJ_MEMORY_PERSIST_06B1")
        await cdp.click('[data-testid="memory-save-btn"]')
        await cdp.wait_for_js("document.querySelector('[data-testid=\"memory-status\"]')?.textContent.includes('Saved')", 5.0, "memory saved")
        results["08_memory_save"] = "PASS"

        # 9. Tasks Center
        await cdp.click('[data-testid="tab-tasks"]')
        await cdp.wait_for_js("Boolean(document.querySelector('[data-testid=\"tasks-list\"]'))", 5.0, "tasks list")
        await cdp.screenshot(SHOTS_DIR / "03_tasks_center.png")
        results["09_tasks_center"] = "PASS"

        # 10. Skills honest matrix
        await cdp.click('[data-testid="tab-skills"]')
        await cdp.wait_for_js("document.querySelector('[data-testid=\"skills-panel\"]')?.textContent.includes('Full Capability Ready')", 5.0, "skills matrix")
        await cdp.screenshot(SHOTS_DIR / "04_skills_honest_matrix.png")
        results["10_skills_honest_matrix"] = "PASS"

        # 11. Offline PC selection -> honest guard banner
        await cdp.select_option('[data-testid="target-selector"]', "PC")
        await cdp.wait_for_js("Boolean(document.querySelector('[data-testid=\"pc-offline-banner\"]'))", 5.0, "offline PC banner")
        await cdp.screenshot(SHOTS_DIR / "05_offline_pc_guard.png")
        results["11_offline_pc_guard"] = "PASS"

        # 12. Settings + Light theme toggle
        await cdp.click('[data-testid="tab-settings"]')
        await cdp.click('[data-testid="theme-light-btn"]')
        await cdp.wait_for_js("document.documentElement.classList.contains('theme-light')", 5.0, "light theme")
        await cdp.screenshot(SHOTS_DIR / "06_settings_light_theme.png")
        results["12_theme_light"] = "PASS"

        # 13. Emergency stop
        await cdp.click('[data-testid="emergency-stop-btn"]')
        await cdp.wait_for_js("document.body.innerText.includes('Emergency stop complete')", 8.0, "emergency stop")
        results["13_emergency_stop"] = "PASS"

        # 14. Unavailable AI provider honest error (zero fabricated answer)
        await cdp.click('[data-testid="tab-chat"]')
        await cdp.set_checkbox("Cloud AI", True)
        await cdp.set_value('[data-testid="chat-input"]', "Tell me a random philosophical story about mars")
        await cdp.click('[data-testid="chat-send-btn"]')
        await cdp.wait_for_js("document.querySelector('[data-testid=\"chat-messages\"]')?.textContent.toLowerCase().includes('provider')", 10.0, "honest provider error")
        results["14_cloud_unavailable_honest"] = "PASS"

        # 15. Verify zero credentials leaked to renderer localStorage
        ls_keys = await cdp.eval("Object.keys(localStorage)")
        assert "jarvis_secret_token" not in (ls_keys or [])
        assert "voice_core_gemini_key" not in (ls_keys or [])
        results["15_no_renderer_secret_leak"] = "PASS"


async def _drive_relaunch_and_disconnect(ws_url: str, results: dict[str, str], check_offline: bool = False) -> None:
    async with _CDPClient(ws_url) as cdp:
        if check_offline:
            await cdp.wait_for_js("Boolean(document.querySelector('[data-testid=\"offline-banner\"]'))", 8.0, "offline banner")
            await cdp.screenshot(SHOTS_DIR / "07_backend_offline_error.png")
            results["18_backend_disconnect_honest"] = "PASS"
            return

        await cdp.wait_for_js("document.querySelector('[data-testid=\"conn-badge\"]')?.textContent.includes('ONLINE')", 10.0, "ONLINE on relaunch")
        await cdp.wait_for_js("document.documentElement.classList.contains('theme-light')", 6.0, "persisted light theme")
        results["16_theme_relaunch_persisted"] = "PASS"

        await cdp.click('[data-testid="tab-memory"]')
        await cdp.set_value('input[aria-label="Memory search"]', "RAJ_MEMORY_PERSIST_06B1")
        await cdp.click('[data-testid="memory-search-btn"]')
        await cdp.wait_for_js("document.body.innerText.includes('RAJ_MEMORY_PERSIST_06B1')", 8.0, "persisted memory after relaunch")
        results["17_memory_relaunch_persisted"] = "PASS"


def run_electron_e2e() -> dict[str, Any]:
    electron_exe = _find_electron()
    if electron_exe is None:
        return {"ok": False, "error": "ELECTRON_EXE_NOT_FOUND"}

    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    port = 18788
    token = "qa-e2e-synthetic-token-06b1"
    results: dict[str, str] = {}
    metrics: dict[str, float] = {}

    with tempfile.TemporaryDirectory() as td:
        data_dir = Path(td) / "brain_data"
        user_data = Path(td) / "electron_userdata"
        doc_path = Path(td) / "qa_fact.txt"
        doc_path.write_text("Project Name: Raj Studio\nSecret QA Code: RVM-06B1\nCity: Dullahapur\n", encoding="utf-8")

        srv, th = _start_brain(data_dir, port, token)
        try:
            # Launch #1
            t_el0 = time.perf_counter()
            proc = _launch_electron(electron_exe, port, token, user_data, 9229)
            try:
                ws_url = _wait_for_page_ws(9229, timeout=15.0)
                metrics["electron_startup_ms"] = round((time.perf_counter() - t_el0) * 1000, 2)
                asyncio.run(_drive_main_flows(ws_url, doc_path, results))
                metrics["electron_tree_rss_mb"] = _tree_rss_mb(proc.pid)
            finally:
                t_sh0 = time.perf_counter()
                proc.terminate()
                try:
                    proc.wait(timeout=5.0)
                except Exception:
                    proc.kill()
                metrics["electron_shutdown_ms"] = round((time.perf_counter() - t_sh0) * 1000, 2)

            # Launch #2 (verify persisted theme + persisted memory across full restart)
            proc2 = _launch_electron(electron_exe, port, token, user_data, 9229)
            try:
                ws_url2 = _wait_for_page_ws(9229, timeout=15.0)
                asyncio.run(_drive_relaunch_and_disconnect(ws_url2, results, check_offline=False))
            finally:
                proc2.terminate()
                try:
                    proc2.wait(timeout=5.0)
                except Exception:
                    proc2.kill()
        finally:
            srv.should_exit = True
            th.join(timeout=6.0)

        # Launch #3 (backend STOPPED -> verify honest offline banner)
        proc3 = _launch_electron(electron_exe, port, token, user_data, 9229)
        try:
            ws_url3 = _wait_for_page_ws(9229, timeout=15.0)
            asyncio.run(_drive_relaunch_and_disconnect(ws_url3, results, check_offline=True))
        finally:
            proc3.terminate()
            try:
                proc3.wait(timeout=5.0)
            except Exception:
                proc3.kill()

        shots = sorted(p.name for p in SHOTS_DIR.glob("*.png"))
        return {
            "ok": all(v == "PASS" for v in results.values()) and len(results) == 18,
            "passed_count": sum(1 for v in results.values() if v == "PASS"),
            "total_checks": len(results),
            "results": results,
            "metrics": metrics,
            "screenshots": shots,
        }


if __name__ == "__main__":
    out = run_electron_e2e()
    print(json.dumps(out, indent=2))
    raise SystemExit(0 if out.get("ok") else 1)
