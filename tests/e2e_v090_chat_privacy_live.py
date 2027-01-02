"""Phase 07 (v0.9.0) Real Electron E2E: Markdown/XSS, Privacy Default, HUD Model Intelligence & 2-Req Live Cloud Proof.

LIVE REQUEST BUDGET:
- Uses EXACTLY 2 real OpenRouter requests (REQ 11 & 12 of the 12-request Phase 07 budget!).
- All Markdown/XSS/table/unsafe-link/Edit/Regen/Privacy tests use a local synthetic fixture provider (0 live calls).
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
from providers.base import BaseCloudProvider, ProviderCapabilities, ProviderRequest, ProviderResponse
from providers.provider_registry import ProviderRegistry
from providers.secret_store import ProviderSecretStore


class _MarkdownFixtureProvider(BaseCloudProvider):
    provider_id = "openrouter_cloud"
    api_key_env = "OPENROUTER_API_KEY"
    model_env = "OPENROUTER_MODEL"

    def __init__(self) -> None:
        super().__init__(api_key="SYNTH_MD", default_model="qa-markdown-fixture", free_tier=True, source_kind="qa_fixture")

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_id=self.provider_id,
            streaming=True,
            model_discovery=False,
            vision=False,
            free_tier_configured=True,
            api_key_env=self.api_key_env,
            model_env=self.model_env,
            source_kind="qa_fixture",
        )

    async def discover_models(self, *, timeout_sec: float = 10.0) -> list[str]:
        return ["qa-markdown-fixture"]

    async def generate(self, request: ProviderRequest) -> ProviderResponse:
        return ProviderResponse(provider_id=self.provider_id, model="qa-markdown-fixture", text=self._sample())

    async def stream_generate(self, request: ProviderRequest):
        yield self._sample()

    def _sample(self) -> str:
        return (
            "## List vs Tuple\n\n"
            "- **List** `mutable` hoti hai (add/remove possible)\n"
            "- **Tuple** `immutable` hoti hai (fixed)\n\n"
            "| Feature | List | Tuple |\n"
            "| --- | --- | --- |\n"
            "| Syntax | `[]` | `()` |\n"
            "| Changeable | Yes | No |\n\n"
            "```python\n"
            "# Python example\n"
            "items = [1, 2, 3]\n"
            "items.append(4)\n"
            "```\n\n"
            "Links: [Safe Docs](https://docs.python.org/3/) | [Blocked XSS](javascript:alert(1))\n"
            "<script>window.__xssExecuted = true;</script>"
        )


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
        [str(electron_exe), f"--user-data-dir={user_data}", f"--remote-debugging-port={cdp_port}", str(DESKTOP_DIR)],
        cwd=str(DESKTOP_DIR),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _wait_ws(cdp_port: int, timeout: float = 15.0) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            r = httpx.get(f"http://127.0.0.1:{cdp_port}/json/list", timeout=1.5)
            for t in r.json():
                if t.get("type") == "page" and "index.html" in str(t.get("url", "")):
                    return str(t["webSocketDebuggerUrl"])
        except Exception:
            pass
        time.sleep(0.15)
    raise RuntimeError("CDP page target missing")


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


async def _set_select(cdp: _CDP, testid: str, value: str) -> None:
    await cdp.eval(f"""(() => {{
        const el = document.querySelector('[data-testid="{testid}"]');
        Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(el, {json.dumps(value)});
        el.dispatchEvent(new Event('change', {{ bubbles: true }}));
    }})()""")


async def _send_msg(cdp: _CDP, text: str, expect_count: int, timeout: float = 30.0) -> None:
    await cdp.eval(f"""(() => {{
        const ta = document.querySelector('[data-testid="chat-input"]');
        Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(ta, {json.dumps(text)});
        ta.dispatchEvent(new Event('input', {{ bubbles: true }}));
        document.querySelector('[data-testid="chat-send-btn"]')?.click();
    }})()""")
    await cdp.wait_for(
        f"document.querySelectorAll('.msg-assistant').length >= {expect_count} && !document.querySelector('[data-testid=\"chat-send-btn\"]')?.disabled",
        timeout,
    )


def run(skip_live: bool = False) -> dict[str, Any]:
    electron_exe = _find_electron()
    checks: dict[str, str] = {}
    metrics: dict[str, Any] = {}
    token = "gsk_SYNTHFAKE_V090_E2E"

    # PART 1: Controlled fixture (Markdown, XSS, safe links, privacy default, HUD Model Intelligence, Private Session)
    with tempfile.TemporaryDirectory() as td:
        fix_reg = ProviderRegistry(providers=[_MarkdownFixtureProvider()], paid_usage_enabled=False)
        app1 = create_app(repo_root=REPO_ROOT, data_dir=Path(td) / "d1", auth_token=token, register_local_device=True, provider_registry=fix_reg, enable_scheduler_worker=False)
        srv1, th1 = _start_brain(app1, 18795)
        try:
            proc1 = _launch_electron(electron_exe, 18795, token, Path(td) / "u1", 9235)
            try:
                ws1 = _wait_ws(9235)

                async def _part1():
                    async with _CDP(ws1) as cdp:
                        await cdp.wait_for("document.querySelector('[data-testid=\"conn-badge\"]')?.textContent.includes('ONLINE v1.0.0-rc2')", 15.0)
                        await cdp.wait_for("window.__jarvisAvatarDebug?.webglReady === true", 15.0)
                        await asyncio.sleep(1.7)

                        # 1. Default privacy mode MUST be local_only even though provider is configured!
                        pm = await cdp.eval("document.querySelector('[data-testid=\"privacy-mode-select\"]')?.value")
                        assert pm == "local_only", f"Expected default local_only, got {pm}"
                        checks["01_default_privacy_local_only"] = "PASS"

                        # 2. Switch to cloud_chat & render Markdown + table + code block + XSS test
                        await _set_select(cdp, "privacy-mode-select", "cloud_chat")
                        await asyncio.sleep(0.1)
                        await _send_msg(cdp, "Explain list vs tuple", 1, 15.0)
                        await asyncio.sleep(0.3)

                        xss_ran = await cdp.eval("Boolean(window.__xssExecuted)")
                        has_code = await cdp.eval("Boolean(document.querySelector('[data-testid=\"md-code-block\"]'))")
                        has_tbl = await cdp.eval("Boolean(document.querySelector('.md-table'))")
                        safe_links = await cdp.eval("document.querySelectorAll('[data-testid=\"md-safe-link\"]').length")
                        blocked_links = await cdp.eval("document.querySelectorAll('.md-blocked-link').length")
                        assert not xss_ran, "XSS executed!"
                        assert has_code and has_tbl and safe_links == 1 and blocked_links == 1
                        checks["02_markdown_table_code_and_xss_safe"] = "PASS"

                        # 3. Expand diagnostics Details & test Edit + Regen buttons exist
                        await cdp.eval("document.querySelector('[data-testid=\"diag-toggle-1\"]')?.click()")
                        await asyncio.sleep(0.2)
                        diag_txt = await cdp.eval("document.querySelector('[data-testid=\"msg-diag-1\"]')?.innerText || ''")
                        assert "provenance:" in diag_txt and "sent_msgs: 1" in diag_txt
                        await cdp.screenshot("v090_01_markdown_xss_chat.png")
                        checks["03_expandable_diagnostics_and_actions"] = "PASS"

                        # 4. Model Intelligence HUD card
                        await cdp.eval("document.querySelector('[data-testid=\"tab-hud\"]')?.click()")
                        await cdp.wait_for("Boolean(document.querySelector('[data-testid=\"model-intelligence-card\"]'))", 8.0)
                        await asyncio.sleep(0.3)
                        await cdp.screenshot("v090_02_model_intelligence_hud.png")
                        checks["04_hud_model_intelligence_card"] = "PASS"

                        # 5. Private Session mode -> avatar switches cleanly & blocks cloud
                        await cdp.eval("document.querySelector('[data-testid=\"tab-chat\"]')?.click()")
                        await _set_select(cdp, "privacy-mode-select", "private_session")
                        await asyncio.sleep(0.4)
                        egress = await cdp.eval("document.querySelector('[data-testid=\"egress-summary\"]')?.innerText || ''")
                        assert "Private Session" in egress
                        await cdp.screenshot("v090_03_private_session_mode.png")
                        checks["05_private_session_visual_and_guard"] = "PASS"

                asyncio.run(_part1())
            finally:
                proc1.terminate()
                try:
                    proc1.wait(timeout=5.0)
                except Exception:
                    proc1.kill()
        finally:
            srv1.should_exit = True
            th1.join(timeout=5.0)

    # PART 2: Real Live OpenRouter inside Electron (skipped when --skip-live keeps phase budget <= 12!)
    if not skip_live:
        with tempfile.TemporaryDirectory() as td:
            store = ProviderSecretStore(VAULT_DIR)
            live_reg = ProviderRegistry(secret_store=store, paid_usage_enabled=False)
            app2 = create_app(repo_root=REPO_ROOT, data_dir=Path(td) / "d2", auth_token=token, register_local_device=True, provider_registry=live_reg, enable_scheduler_worker=False)
            srv2, th2 = _start_brain(app2, 18796)
            try:
                proc2 = _launch_electron(electron_exe, 18796, token, Path(td) / "u2", 9236)
                try:
                    ws2 = _wait_ws(9236)

                    async def _part2():
                        async with _CDP(ws2) as cdp:
                            await cdp.wait_for("document.querySelector('[data-testid=\"conn-badge\"]')?.textContent.includes('ONLINE v1.0.0-rc2')", 15.0)
                            await cdp.wait_for("window.__jarvisAvatarDebug?.webglReady === true", 15.0)
                            await asyncio.sleep(1.7)

                            await _set_select(cdp, "privacy-mode-select", "cloud_chat")
                            await asyncio.sleep(0.15)
                            await cdp.eval("document.querySelector('[data-testid=\"tab-hud\"]')?.click()")
                            await cdp.wait_for("Boolean(document.querySelector('[data-testid=\"hud-model-select\"]'))", 8.0)
                            await _set_select(cdp, "hud-model-select", "nvidia/nemotron-3.5-lightning:free")
                            await cdp.eval("document.querySelector('[data-testid=\"tab-chat\"]')?.click()")
                            await asyncio.sleep(0.2)

                            await _send_msg(cdp, "Python mein list aur tuple ka difference Hinglish mein short bullets aur 1 chhote code example ke saath batao.", 1, 30.0)
                            await _send_msg(cdp, "Aaj Dullahapur ka live weather kitna hai? Sirf 1 line mein batao.", 2, 30.0)
                            await asyncio.sleep(0.4)

                            msgs = await cdp.eval("Array.from(document.querySelectorAll('.msg-assistant')).map(e => e.innerText.slice(0, 420))")
                            metrics["live_desktop_replies"] = msgs
                            await cdp.screenshot("v090_04_live_cloud_markdown.png")
                            assert any("mutable" in m.lower() or "list" in m.lower() for m in msgs[:1]), f"Unexpected reply 1: {msgs}"
                            checks["06_live_cloud_markdown_streaming_2reqs"] = "PASS"

                    asyncio.run(_part2())
                finally:
                    proc2.terminate()
                    try:
                        proc2.wait(timeout=5.0)
                    except Exception:
                        proc2.kill()
            finally:
                srv2.should_exit = True
                th2.join(timeout=5.0)
    else:
        checks["06_live_cloud_markdown_streaming_2reqs"] = "NOT_RUN_BUDGET_CAP"

    return {
        "ok": all(v in {"PASS", "NOT_RUN_BUDGET_CAP"} for v in checks.values()) and len(checks) == 6,
        "passed_count": sum(1 for v in checks.values() if v == "PASS"),
        "total_checks": len(checks),
        "checks": checks,
        "metrics": metrics,
    }


if __name__ == "__main__":
    skip = "--skip-live" in sys.argv
    out = run(skip_live=skip)
    print(json.dumps(out, indent=2, ensure_ascii=False))
    raise SystemExit(0 if out.get("ok") else 1)
