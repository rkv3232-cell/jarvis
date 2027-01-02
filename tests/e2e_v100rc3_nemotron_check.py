"""Phase 09B (v1.0.0-rc3) Bounded 2-Req Live Verification of AUTO Nemotron Forwarding Fix inside Real Electron.

STRICT BUDGET: EXACTLY 2 live zero-cost OpenRouter requests (NO retries!).
"""

from __future__ import annotations

import asyncio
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
OUT_JSON = VAULT_DIR / "phase09b_nemotron_2req.json"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.api import create_app
from providers.provider_registry import ProviderRegistry
from providers.secret_store import ProviderSecretStore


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

    async def wait_for(self, expr: str, timeout: float = 20.0) -> None:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if await self.eval(f"Boolean({expr})"):
                return
            await asyncio.sleep(0.1)
        raise TimeoutError(f"Timeout: {expr}")


def main() -> None:
    store = ProviderSecretStore(VAULT_DIR)
    live_reg = ProviderRegistry(secret_store=store, paid_usage_enabled=False)
    token = "TOK_SYNTH_P09B_NEM"
    results: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as td:
        app = create_app(repo_root=REPO_ROOT, data_dir=Path(td) / "d", auth_token=token, register_local_device=True, provider_registry=live_reg, enable_scheduler_worker=False)
        srv, th = _start_brain(app, 18801)
        try:
            env = os.environ.copy()
            env["JARVIS_BRAIN_URL"] = "http://127.0.0.1:18801"
            env["JARVIS_CORE_TOKEN"] = token
            env["JARVIS_QA_MODE"] = "1"
            proc = subprocess.Popen(
                [str(DESKTOP_DIR / "node_modules" / "electron" / "dist" / "electron.exe"), f"--user-data-dir={Path(td)/'u'}", "--remote-debugging-port=9241", "--disable-backgrounding-occluded-windows", str(DESKTOP_DIR)],
                cwd=str(DESKTOP_DIR), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            try:
                ws_url = _wait_ws(9241)

                async def _go():
                    async with _CDP(ws_url) as cdp:
                        await cdp.wait_for("document.querySelector('[data-testid=\"conn-badge\"]')?.textContent.includes('ONLINE')", 15.0)
                        await cdp.eval("""(() => {
                            const el = document.querySelector('[data-testid="privacy-mode-select"]');
                            Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(el, 'cloud_chat');
                            el.dispatchEvent(new Event('change', { bubbles: true }));
                        })()""")
                        await asyncio.sleep(0.15)
                        await cdp.eval("""(() => {
                            const cb = document.querySelector('[data-testid="safe-history-toggle"]');
                            if (cb && !cb.checked) cb.click();
                        })()""")

                        for idx, prompt in [
                            (1, "Python mein list aur tuple ka difference Hinglish mein 2 bullets aur tiny code block mein batao."),
                            (2, "Isko 2 short lines mein aur simple karo."),
                        ]:
                            t0 = time.perf_counter()
                            await cdp.eval(f"""(() => {{
                                const ta = document.querySelector('[data-testid="chat-input"]');
                                Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(ta, {json.dumps(prompt)});
                                ta.dispatchEvent(new Event('input', {{ bubbles: true }}));
                                document.querySelector('[data-testid="chat-send-btn"]')?.click();
                            }})()""")
                            await cdp.wait_for(
                                f"document.querySelectorAll('.msg-assistant').length >= {idx} && !document.querySelector('[data-testid=\"chat-send-btn\"]')?.disabled",
                                32.0,
                            )
                            ms = round((time.perf_counter() - t0) * 1000.0, 1)
                            info = await cdp.eval(f"""(() => {{
                                const el = document.querySelectorAll('.msg-assistant')[{idx-1}];
                                const tog = el?.querySelector('[data-testid^="diag-toggle-"]');
                                if (tog && tog.textContent === 'Details') tog.click();
                                const dg = el?.querySelector('[data-testid^="msg-diag-"]');
                                return {{ text: el?.innerText || '', diag: dg?.innerText || '' }};
                            }})()""")
                            results.append({"req": idx, "prompt": prompt, "total_ms": ms, "text": info["text"][:400], "diag": info["diag"][:300]})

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

    OUT_JSON.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
