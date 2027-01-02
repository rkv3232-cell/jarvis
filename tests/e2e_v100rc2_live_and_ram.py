"""Phase 09A (v1.0.0-rc2) Real Electron Desktop Live Model Comparison (6/6 max!) & Process-Tree Voice RAM Profile.

Strict Budgets:
- EXACTLY 6 live zero-cost OpenRouter requests inside real Electron desktop (NO retries past 6!).
- ZERO live STT calls here (3/3 already executed against Groq whisper-large-v3-turbo).
- ZERO owner microphone capture.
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
VAULT_DIR = REPO_ROOT / "data"
SHOTS_DIR = REPO_ROOT / "docs" / "DESKTOP_SCREENSHOTS"
OUT_JSON = VAULT_DIR / "phase09a_desktop_live_and_ram.json"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.api import create_app
from providers.provider_registry import ProviderRegistry
from providers.secret_store import ProviderSecretStore


def _find_electron() -> Path:
    return DESKTOP_DIR / "node_modules" / "electron" / "dist" / "electron.exe"


def _tree_mem(root_pid: int, backend_pid: int | None = None) -> dict[str, Any]:
    buckets: dict[str, float] = {"main": 0.0, "renderer": 0.0, "gpu": 0.0, "audio_utility": 0.0, "other": 0.0}
    procs = 0
    try:
        parent = psutil.Process(root_pid)
        all_p = [parent] + parent.children(recursive=True)
    except Exception:
        return {"total": 0.0, **buckets, "procs": 0, "backend_mb": 0.0}

    for p in all_p:
        try:
            rss_mb = p.memory_info().rss / (1024 * 1024)
            cmd = " ".join(p.cmdline()).lower()
            procs += 1
            if p.pid == root_pid:
                buckets["main"] += rss_mb
            elif "--type=gpu-process" in cmd:
                buckets["gpu"] += rss_mb
            elif "--type=renderer" in cmd:
                buckets["renderer"] += rss_mb
            elif "--type=utility" in cmd and ("audio" in cmd or "media" in cmd or "video_capture" in cmd):
                buckets["audio_utility"] += rss_mb
            elif "--type=utility" in cmd:
                buckets["other"] += rss_mb
            else:
                buckets["other"] += rss_mb
        except Exception:
            continue

    backend_mb = 0.0
    if backend_pid:
        try:
            backend_mb = psutil.Process(backend_pid).memory_info().rss / (1024 * 1024)
        except Exception:
            pass
    total = sum(buckets.values())
    return {
        "total": round(total, 2),
        "main": round(buckets["main"], 2),
        "renderer": round(buckets["renderer"], 2),
        "gpu": round(buckets["gpu"], 2),
        "audio_utility": round(buckets["audio_utility"], 2),
        "other": round(buckets["other"], 2),
        "procs": procs,
        "backend_mb": round(backend_mb, 2),
    }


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
    raise RuntimeError("Brain failed to start")


def _launch_electron(electron_exe: Path, port: int, token: str, user_data: Path, cdp_port: int) -> subprocess.Popen:
    env = os.environ.copy()
    env["JARVIS_BRAIN_URL"] = f"http://127.0.0.1:{port}"
    env["JARVIS_CORE_TOKEN"] = token
    env["JARVIS_QA_MODE"] = "1"
    return subprocess.Popen(
        [
            str(electron_exe),
            f"--user-data-dir={user_data}",
            f"--remote-debugging-port={cdp_port}",
            "--disable-backgrounding-occluded-windows",
            str(DESKTOP_DIR),
        ],
        cwd=str(DESKTOP_DIR),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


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
    raise RuntimeError("CDP page not found")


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
                if "error" in msg:
                    raise RuntimeError(f"CDP {method}: {msg['error']}")
                return msg.get("result", {})

    async def eval(self, expr: str) -> Any:
        r = await self.send("Runtime.evaluate", {"expression": expr, "awaitPromise": True, "returnByValue": True})
        if r.get("exceptionDetails"):
            raise RuntimeError(str(r["exceptionDetails"]))
        return r.get("result", {}).get("value")

    async def wait_for(self, expr: str, timeout: float = 20.0) -> None:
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


async def _set_select(cdp: _CDP, testid: str, value: str) -> None:
    await cdp.eval(f"""(() => {{
        const el = document.querySelector('[data-testid="{testid}"]');
        if (!el) return;
        Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(el, {json.dumps(value)});
        el.dispatchEvent(new Event('change', {{ bubbles: true }}));
    }})()""")


async def _send_desktop_chat(cdp: _CDP, text: str, expected_assistant_count: int, timeout: float = 32.0) -> dict[str, Any]:
    t0 = time.perf_counter()
    await cdp.eval(f"""(() => {{
        const ta = document.querySelector('[data-testid="chat-input"]');
        Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(ta, {json.dumps(text)});
        ta.dispatchEvent(new Event('input', {{ bubbles: true }}));
        document.querySelector('[data-testid="chat-send-btn"]')?.click();
    }})()""")
    await cdp.wait_for(
        f"document.querySelectorAll('.msg-assistant').length >= {expected_assistant_count} && !document.querySelector('[data-testid=\"chat-send-btn\"]')?.disabled",
        timeout,
    )
    total_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    idx = expected_assistant_count - 1
    info = await cdp.eval(f"""(() => {{
        const nodes = document.querySelectorAll('.msg-assistant');
        const el = nodes[{idx}];
        if (!el) return {{text: '', diag: ''}};
        const tog = el.querySelector('[data-testid^="diag-toggle-"]');
        if (tog && tog.textContent === 'Details') tog.click();
        const diagEl = el.querySelector('[data-testid^="msg-diag-"]');
        return {{ text: el.innerText || '', diag: diagEl ? diagEl.innerText : '' }};
    }})()""")
    return {"total_ms": total_ms, "text": info["text"][:450], "diag": info["diag"][:300]}


def run(skip_live: bool = False) -> dict[str, Any]:
    electron_exe = _find_electron()
    token = "TOK_SYNTH_P09A_E2E"
    store = ProviderSecretStore(VAULT_DIR)
    live_reg = ProviderRegistry(secret_store=store, paid_usage_enabled=False)

    ram_profile: dict[str, Any] = {}
    live_results: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory() as td:
        app = create_app(
            repo_root=REPO_ROOT,
            data_dir=Path(td) / "d_p09a",
            auth_token=token,
            register_local_device=True,
            provider_registry=live_reg,
            enable_scheduler_worker=False,
        )
        srv, th = _start_brain(app, 18799)
        try:
            proc = _launch_electron(electron_exe, 18799, token, Path(td) / "u_p09a", 9239)
            try:
                ws_url = _wait_ws(9239)

                async def _flow():
                    async with _CDP(ws_url) as cdp:
                        await cdp.send("Page.bringToFront")
                        await cdp.wait_for("document.querySelector('[data-testid=\"conn-badge\"]')?.textContent.includes('ONLINE v1.0.0-rc2')", 15.0)
                        await cdp.wait_for("window.__jarvisAvatarDebug?.webglReady === true", 15.0)
                        await asyncio.sleep(1.5)

                        # 1. COLD STARTUP (no voice interaction at all — verify lazy audio fix!)
                        ram_profile["cold_no_voice"] = _tree_mem(proc.pid, os.getpid())
                        await cdp.screenshot("v100rc2_01_cold_no_voice.png")

                        # 2. Check Settings -> Groq STT READY + HINDI_VOICE_UNAVAILABLE + SYSTEM_NATIVE_READY
                        await cdp.eval("document.querySelector('[data-testid=\"tab-settings\"]')?.click()")
                        await cdp.wait_for("Boolean(document.querySelector('[data-testid=\"voice-settings-section\"]'))", 10.0)
                        await cdp.wait_for("document.querySelector('[data-testid=\"voice-tts-status\"]')?.textContent.includes('SYSTEM_NATIVE_READY')", 12.0)
                        stt_badge = await cdp.eval("document.querySelector('[data-testid=\"voice-stt-status\"]')?.textContent || ''")
                        hindi_badge = await cdp.eval("document.querySelector('[data-testid=\"voice-hindi-status\"]')?.textContent || ''")
                        await cdp.eval("document.querySelector('[data-testid=\"voice-settings-section\"]')?.scrollIntoView({block:'end'})")
                        await asyncio.sleep(0.2)
                        await cdp.screenshot("v100rc2_02_groq_stt_ready_settings.png")
                        ram_profile["voice_badges"] = {"stt": stt_badge, "hindi": hindi_badge}

                        # 3. First voice playback -> measure RAM during speaking & after 4.5s idle AudioContext close!
                        await cdp.eval("document.querySelector('[data-testid=\"test-voice-btn\"]')?.click()")
                        await asyncio.sleep(5.0)
                        ram_profile["during_first_voice"] = _tree_mem(proc.pid, os.getpid())
                        await cdp.eval("document.querySelector('[data-testid=\"settings-stop-voice-btn\"]')?.click()")
                        await asyncio.sleep(4.5)
                        ram_profile["post_voice_idle_4s"] = _tree_mem(proc.pid, os.getpid())

                        # 4. Renderer switch 3D -> 2D -> 3D
                        await _set_select(cdp, "renderer-select", "canvas-orb-2d")
                        await asyncio.sleep(0.5)
                        await _set_select(cdp, "renderer-select", "robot-3d")
                        await asyncio.sleep(0.6)
                        ram_profile["after_renderer_switch"] = _tree_mem(proc.pid, os.getpid())

                        # 5. Live 6-Request Desktop Model Comparison (MAX 6!)
                        if not skip_live:
                            await cdp.eval("document.querySelector('[data-testid=\"tab-chat\"]')?.click()")
                            await asyncio.sleep(0.2)
                            await _set_select(cdp, "privacy-mode-select", "cloud_chat")
                            await asyncio.sleep(0.15)
                            # Ensure safe history checked for REQ 5 follow-up test
                            await cdp.eval("""(() => {
                                const cb = document.querySelector('[data-testid="safe-history-toggle"]');
                                if (cb && !cb.checked) cb.click();
                            })()""")

                            # Helper to switch manual model on HUD
                            async def _pick_model(model_id: str) -> None:
                                await cdp.eval("document.querySelector('[data-testid=\"tab-hud\"]')?.click()")
                                await cdp.wait_for("Boolean(document.querySelector('[data-testid=\"hud-model-select\"]'))", 8.0)
                                await _set_select(cdp, "hud-model-select", model_id)
                                await cdp.eval("document.querySelector('[data-testid=\"tab-chat\"]')?.click()")
                                await asyncio.sleep(0.15)

                            plan = [
                                (1, "liquid/lfm-3-1.7b:free", "20 + 22 kitna hota hai? Short Hinglish mein jawab do."),
                                (2, "liquid/lfm-3-1.7b:free", "Python mein list aur tuple ka difference Hinglish mein 2 short bullets aur tiny code example se batao."),
                                (3, "nvidia/nemotron-3.5-lightning:free", "20 + 22 kitna hota hai? Short Hinglish mein jawab do."),
                                (4, "nvidia/nemotron-3.5-lightning:free", "Python mein list aur tuple ka difference Hinglish mein 2 short bullets aur tiny code example se batao."),
                                (5, "nvidia/nemotron-3.5-lightning:free", "Isko aur simple language mein 2 lines mein short karo."),
                                (6, "nvidia/nemotron-3.5-lightning:free", "Reply ONLY valid JSON with keys topic and mutable for Python list."),
                            ]
                            cur_model = ""
                            for idx, model_id, prompt in plan:
                                if model_id != cur_model:
                                    await _pick_model(model_id)
                                    cur_model = model_id
                                res = await _send_desktop_chat(cdp, prompt, idx, 32.0)
                                live_results.append({"req": idx, "model": model_id, "prompt": prompt, **res})
                                if idx == 4:
                                    await cdp.screenshot("v100rc2_03_live_desktop_nemotron.png")

                asyncio.run(_flow())
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
        finally:
            srv.should_exit = True
            th.join(timeout=5)

    out = {"ram_profile": ram_profile, "live_results": live_results}
    OUT_JSON.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return out


if __name__ == "__main__":
    run(skip_live=("--skip-live" in sys.argv))
