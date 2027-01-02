"""Phase 08 (v1.0.0-rc1) Real Electron E2E: Voice Controls, Real Windows SAPI TTS, 3D Audio Sync & 1-Req Live Stream Proof.

LIVE REQUEST BUDGET:
- Uses AT MOST 1 real OpenRouter request (REQ 3 / 4 total Phase 08 budget; 1 safety margin left!).
- Voice TTS tests use built-in OS-native Windows SAPI (0 network calls, 0 paid usage).
- Mic stays strictly OFF throughout unattended testing (no owner microphone recording).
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
    return DESKTOP_DIR / "node_modules" / "electron" / "dist" / "electron.exe"


def _start_brain(app: Any, port: int):
    cfg = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    srv = uvicorn.Server(cfg)
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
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
    deadline = time.monotonic() + 18.0
    while time.monotonic() < deadline:
        try:
            tabs = httpx.get(f"http://127.0.0.1:{cdp_port}/json", timeout=2.0).json()
            for t in tabs:
                if t.get("type") == "page" and "index.html" in t.get("url", ""):
                    return str(t["webSocketDebuggerUrl"])
        except Exception:
            pass
        time.sleep(0.25)
    raise RuntimeError("Electron CDP page not found")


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

    async def wait_for(self, expr: str, timeout: float = 15.0) -> None:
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
        Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(el, {json.dumps(value)});
        el.dispatchEvent(new Event('change', {{ bubbles: true }}));
    }})()""")


def run(skip_live: bool = False) -> dict[str, Any]:
    electron_exe = _find_electron()
    checks: dict[str, str] = {}
    metrics: dict[str, Any] = {}
    token = "TOK_SYNTH_V100_E2E"

    with tempfile.TemporaryDirectory() as td:
        # Use real DPAPI vault ONLY when live test is enabled (1 bounded request)
        if not skip_live and (VAULT_DIR / "providers_config.json").exists():
            store = ProviderSecretStore(VAULT_DIR)
            live_reg = ProviderRegistry(secret_store=store, paid_usage_enabled=False)
            app = create_app(
                repo_root=REPO_ROOT,
                data_dir=Path(td) / "data_v100",
                auth_token=token,
                register_local_device=True,
                provider_registry=live_reg,
                enable_scheduler_worker=False,
            )
        else:
            app = create_app(
                repo_root=REPO_ROOT,
                data_dir=Path(td) / "data_v100",
                auth_token=token,
                register_local_device=True,
                enable_scheduler_worker=False,
            )

        srv, th = _start_brain(app, 18798)
        try:
            proc = _launch_electron(electron_exe, 18798, token, Path(td) / "u_v100", 9238)
            try:
                ws_url = _wait_ws(9238)

                async def _flow():
                    async with _CDP(ws_url) as cdp:
                        await cdp.send("Page.bringToFront")
                        await cdp.wait_for("document.querySelector('[data-testid=\"conn-badge\"]')?.textContent.includes('ONLINE v1.0.0-rc4')", 15.0)
                        await cdp.wait_for("window.__jarvisAvatarDebug?.webglReady === true", 15.0)
                        await asyncio.sleep(1.7)

                        # 1. Privacy & mic defaults: OFF / local_only
                        pm = await cdp.eval("document.querySelector('[data-testid=\"privacy-mode-select\"]')?.value")
                        mic_active = await cdp.eval("window.__jarvisAvatarDebug?.micActive")
                        audio_lvl0 = await cdp.eval("window.__jarvisAvatarDebug?.audioLevel")
                        assert pm == "local_only", f"Expected local_only, got {pm}"
                        assert mic_active is False, f"Expected mic OFF, got {mic_active}"
                        assert audio_lvl0 == 0, f"Expected 0 idle audioLevel, got {audio_lvl0}"
                        await cdp.screenshot("v100_01_chat_voice_bar.png")
                        checks["01_defaults_mic_off_local_only"] = "PASS"

                        # 2. Settings -> Voice section & honest status badges
                        await cdp.eval("document.querySelector('[data-testid=\"tab-settings\"]')?.click()")
                        await cdp.wait_for("Boolean(document.querySelector('[data-testid=\"voice-settings-section\"]'))", 10.0)
                        await cdp.wait_for("document.querySelector('[data-testid=\"voice-tts-status\"]')?.textContent.includes('SYSTEM_NATIVE_READY')", 12.0)
                        stt_txt = await cdp.eval("document.querySelector('[data-testid=\"voice-stt-status\"]')?.textContent || ''")
                        consent_chk = await cdp.eval("document.querySelector('[data-testid=\"explicit-audio-consent-toggle\"]')?.checked")
                        voice_count = await cdp.eval("document.querySelectorAll('[data-testid=\"tts-voice-select\"] option').length")
                        assert "STT_UNAVAILABLE" in stt_txt or "STT:" in stt_txt, f"Expected honest STT status badge, got {stt_txt}"
                        assert consent_chk is False, "Expected explicit audio consent OFF by default"
                        assert voice_count >= 2, f"Expected installed SAPI voices, got {voice_count} options"
                        metrics["installed_sapi_voice_options"] = voice_count - 1
                        await cdp.eval("document.querySelector('[data-testid=\"voice-settings-section\"]')?.scrollIntoView({block:'end'})")
                        await asyncio.sleep(0.3)
                        await cdp.screenshot("v100_02_voice_settings.png")
                        checks["02_voice_settings_honest_status_and_voices"] = "PASS"

                        # 3. Click Test Voice -> real Windows SAPI WAV -> non-zero audioLevel -> robot speaking!
                        await cdp.eval("document.querySelector('[data-testid=\"test-voice-btn\"]')?.click()")
                        peak = 0.0
                        saw_speaking = False
                        saw_meta = ""
                        deadline = time.monotonic() + 18.0
                        dbg_samples = []
                        while time.monotonic() < deadline:
                            st = await cdp.eval("""({
                                state: window.__jarvisAvatarDebug?.state || '',
                                fps: window.__jarvisAvatarDebug?.fps || 0,
                                hidden: document.hidden,
                                vis: document.visibilityState,
                                tag: document.querySelector('.orb-state-tag')?.textContent || '',
                                lvl: window.__jarvisAvatarDebug?.audioLevel || 0,
                                meta: document.querySelector('[data-testid="voice-last-meta"]')?.textContent || '',
                                err: document.querySelector('[data-testid="voice-settings-error"]')?.textContent || '',
                                vState: document.querySelector('[data-testid="voice-state-pill"]')?.textContent || '',
                                stopVis: Boolean(document.querySelector('[data-testid="settings-stop-voice-btn"]'))
                            })""")
                            if st["state"] == "speaking" or st["stopVis"] or st["meta"] or st["err"]:
                                if len(dbg_samples) < 12:
                                    dbg_samples.append(st)
                            if st["state"] == "speaking" or st["stopVis"]:
                                saw_speaking = True
                            if st["lvl"] > peak:
                                peak = float(st["lvl"])
                            if st["meta"]:
                                saw_meta = st["meta"]
                            if saw_speaking and peak > 0.02 and saw_meta:
                                await cdp.screenshot("v100_03_voice_speaking_robot.png")
                                break
                            await asyncio.sleep(0.08)
                        metrics["peak_robot_audio_level"] = round(peak, 4)
                        metrics["last_tts_meta"] = saw_meta
                        assert saw_speaking, f"Test Voice never entered speaking state; samples={dbg_samples[:4]}"
                        assert peak > 0.02, f"Expected genuine non-zero audioLevel during playback, got {peak}; samples={dbg_samples}"
                        checks["03_real_sapi_tts_and_3d_audio_sync"] = "PASS"

                        # 4. Stop Playback -> audioLevel resets strictly to 0
                        await cdp.eval("document.querySelector('[data-testid=\"settings-stop-voice-btn\"]')?.click()")
                        await asyncio.sleep(0.4)
                        lvl_after = await cdp.eval("window.__jarvisAvatarDebug?.audioLevel || 0")
                        assert lvl_after == 0, f"Expected audioLevel reset to 0 after Stop, got {lvl_after}"
                        checks["04_stop_playback_resets_audio_level"] = "PASS"

                        # 5. Live OpenRouter streaming verification in React Desktop (REQ 3 / 4 max!)
                        await cdp.eval("document.querySelector('[data-testid=\"tab-chat\"]')?.click()")
                        await asyncio.sleep(0.3)
                        if not skip_live and (VAULT_DIR / "providers_config.json").exists():
                            await _set_select(cdp, "privacy-mode-select", "cloud_chat")
                            await asyncio.sleep(0.2)
                            t_req = time.perf_counter()
                            await cdp.eval("""(() => {
                                const ta = document.querySelector('[data-testid="chat-input"]');
                                Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(ta, '20 + 22 kitna hota hai? Sirf 4 Hinglish words mein jawab do.');
                                ta.dispatchEvent(new Event('input', { bubbles: true }));
                                document.querySelector('[data-testid="chat-send-btn"]')?.click();
                            })()""")
                            await cdp.wait_for(
                                "document.querySelectorAll('.msg-assistant').length >= 1 && !document.querySelector('[data-testid=\"chat-send-btn\"]')?.disabled",
                                30.0,
                            )
                            metrics["live_desktop_stream_total_ms"] = round((time.perf_counter() - t_req) * 1000.0, 1)
                            await cdp.eval("document.querySelector('[data-testid=\"diag-toggle-1\"]')?.click()")
                            await asyncio.sleep(0.25)
                            ans_txt = await cdp.eval("document.querySelector('.msg-assistant')?.innerText || ''")
                            diag_txt = await cdp.eval("document.querySelector('[data-testid=\"msg-diag-1\"]')?.innerText || ''")
                            assert "42" in ans_txt, f"Expected '42' in live reply, got: {ans_txt}"
                            assert "openrouter_cloud" in diag_txt, f"Expected openrouter_cloud provenance, got: {diag_txt}"
                            metrics["live_desktop_reply"] = ans_txt[:120]
                            metrics["live_desktop_diag"] = diag_txt[:220]
                            await cdp.screenshot("v100_04_live_stream_cloud.png")
                            checks["05_live_desktop_stream_req4_of_4"] = "PASS"
                        else:
                            checks["05_live_desktop_stream_req4_of_4"] = "SKIPPED"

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

    out = {"ok": all(v in ("PASS", "SKIPPED") for v in checks.values()), "checks": checks, "metrics": metrics}
    print(json.dumps(out, indent=2, ensure_ascii=False))
    if not out["ok"]:
        sys.exit(1)
    return out


if __name__ == "__main__":
    run(skip_live=("--skip-live" in sys.argv))
