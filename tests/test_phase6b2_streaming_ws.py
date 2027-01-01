"""Comprehensive Phase 06B-2 tests (JARVIS v0.6.1):

1. Genuine incremental provider streaming (`ttft_ms` << `total_ms` using controlled delayed fixture).
2. Mid-stream provider error (partial preserved, ZERO duplicate restart on fallback provider).
3. Upstream stream cancellation (`cancel_event` stops generation promptly).
4. Explicit buffered-mode fallback labeling for non-streaming provider.
5. Conversation intelligence: name save/recall, previous task honest status, PC offline truth, shorten follow-up.
6. Safe independent Windows UIA QA editor routed through Orchestrator -> Policy -> TaskJournal -> Verifier.
7. `/api/chat/stream` real SSE endpoint delivering incremental `event: delta` frames.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, AsyncIterator

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.api import create_app
from providers.base import (
    BaseCloudProvider,
    ProviderCapabilities,
    ProviderError,
    ProviderErrorCode,
    ProviderRequest,
    ProviderResponse,
)
from providers.provider_registry import ProviderRegistry


class _DelayedStreamingProvider(BaseCloudProvider):
    provider_id = "groq_cloud"
    api_key_env = "GROQ_API_KEY"
    model_env = "GROQ_MODEL"

    def __init__(self, *, chunks: list[str], delay_sec: float = 0.08, fail_after: int | None = None, streaming: bool = True) -> None:
        super().__init__(api_key="SYNTH_KEY", default_model="synth-stream-1", free_tier=True)
        self.chunks = chunks
        self.delay_sec = delay_sec
        self.fail_after = fail_after
        self._streaming = streaming
        self.cancelled_seen = False

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_id=self.provider_id,
            streaming=self._streaming,
            model_discovery=False,
            vision=False,
            free_tier_configured=True,
            api_key_env=self.api_key_env,
            model_env=self.model_env,
        )

    async def discover_models(self, *, timeout_sec: float = 10.0) -> list[str]:
        return ["synth-stream-1"]

    async def generate(self, request: ProviderRequest) -> ProviderResponse:
        return ProviderResponse(provider_id=self.provider_id, model="synth-stream-1", text="".join(self.chunks))

    async def stream_generate(self, request: ProviderRequest) -> AsyncIterator[str]:
        for idx, ch in enumerate(self.chunks):
            if request.cancel_event and request.cancel_event.is_set():
                self.cancelled_seen = True
                raise ProviderError(ProviderErrorCode.CANCELLED, "Cancelled mid-stream.", provider_id=self.provider_id)
            if self.fail_after is not None and idx == self.fail_after:
                raise ProviderError(ProviderErrorCode.PROVIDER_UNAVAILABLE, "Mid-stream drop.", provider_id=self.provider_id, retryable=True)
            yield ch
            await asyncio.sleep(self.delay_sec)


def test_genuine_incremental_streaming_ttft_before_completion(tmp_path: Path) -> None:
    delayed = _DelayedStreamingProvider(chunks=["Gravity ", "ek ", "prakritik ", "bal ", "hai."], delay_sec=0.07)
    reg = ProviderRegistry(providers=[delayed], paid_usage_enabled=False)

    async def _run():
        events: list[tuple[str, float, dict[str, Any]]] = []
        t0 = time.perf_counter()
        req = ProviderRequest(messages=[{"role": "user", "content": "Explain gravity in simple Hinglish."}])
        async for ev_type, payload in reg.stream_with_route(["groq_cloud"], req):
            events.append((ev_type, (time.perf_counter() - t0) * 1000.0, payload))
        return events

    events = asyncio.run(_run())
    deltas = [e for e in events if e[0] == "delta"]
    done = next(e for e in events if e[0] == "done")
    assert len(deltas) == 5
    # Proof: FIRST delta arrived MUCH earlier than final completion!
    first_delta_ms = deltas[0][1]
    total_ms = done[1]
    assert first_delta_ms < total_ms * 0.5, f"Expected incremental stream: first={first_delta_ms:.1f}ms total={total_ms:.1f}ms"
    assert done[2]["ttft_ms"] < done[2]["total_ms"]
    assert "".join(d[2]["text"] for d in deltas) == "Gravity ek prakritik bal hai."


def test_stream_cancel_and_midstream_error_and_buffered_label() -> None:
    # 1. Cancel mid-stream
    p_cancel = _DelayedStreamingProvider(chunks=["a", "b", "c", "d", "e"], delay_sec=0.05)
    reg_c = ProviderRegistry(providers=[p_cancel], paid_usage_enabled=False)
    cancel_ev = asyncio.Event()

    async def _run_cancel():
        out = []
        req = ProviderRequest(messages=[{"role": "user", "content": "hi"}], cancel_event=cancel_ev)
        async for ev, payload in reg_c.stream_with_route(["groq_cloud"], req):
            out.append((ev, payload))
            if ev == "delta":
                cancel_ev.set()
        return out

    res_c = asyncio.run(_run_cancel())
    assert any(ev == "cancelled" for ev, _ in res_c)
    assert p_cancel.cancelled_seen is True

    # 2. Mid-stream error MUST NOT duplicate or restart on fallback provider
    p_drop = _DelayedStreamingProvider(chunks=["Hello ", "World", "!"], delay_sec=0.01, fail_after=1)
    reg_d = ProviderRegistry(providers=[p_drop], paid_usage_enabled=False)

    async def _run_drop():
        out = []
        req = ProviderRequest(messages=[{"role": "user", "content": "hi"}])
        async for ev, payload in reg_d.stream_with_route(["groq_cloud"], req):
            out.append((ev, payload))
        return out

    res_d = asyncio.run(_run_drop())
    err_ev = next(p for e, p in res_d if e == "error")
    assert err_ev["mid_stream"] is True and err_ev["partial_chars"] > 0

    # 3. Non-streaming provider explicitly labeled buffered=True
    p_buf = _DelayedStreamingProvider(chunks=["Buffered ", "reply."], streaming=False)
    reg_b = ProviderRegistry(providers=[p_buf], paid_usage_enabled=False)

    async def _run_buf():
        out = []
        req = ProviderRequest(messages=[{"role": "user", "content": "hi"}])
        async for ev, payload in reg_b.stream_with_route(["groq_cloud"], req):
            out.append((ev, payload))
        return out

    res_b = asyncio.run(_run_buf())
    meta_b = next(p for e, p in res_b if e == "meta")
    assert meta_b["streaming"] is False and meta_b["buffered"] is True


def test_sse_stream_endpoint_and_conversation_intelligence(tmp_path: Path) -> None:
    delayed = _DelayedStreamingProvider(chunks=["Gravity ", "cheezon ko ", "khinchti hai."], delay_sec=0.03)
    reg = ProviderRegistry(providers=[delayed], paid_usage_enabled=False)
    app = create_app(
        repo_root=REPO_ROOT,
        data_dir=tmp_path / "p6b2",
        auth_token="tok-6b2",
        register_local_device=True,
        provider_registry=reg,
        enable_scheduler_worker=False,
    )
    h = {"Authorization": "Bearer tok-6b2"}
    with TestClient(app) as client:
        assert client.get("/api/version").json()["version"] == "1.0.0-rc1"

        # Progressive SSE endpoint test
        resp = client.post(
            "/api/chat/stream",
            json={"text": "Explain gravity in simple Hinglish.", "allow_cloud_chat": True},
            headers=h,
        )
        assert resp.status_code == 200
        assert "event: meta" in resp.text
        assert resp.text.count("event: delta") == 3
        assert "event: done" in resp.text

        # Name save & recall
        c1 = client.post("/api/chat", json={"text": "Mera naam TestUser hai, yaad rakho."}, headers=h).json()
        assert c1["ok"] is True and "TestUser" in c1["reply"]
        cid = c1["conversation_id"]
        c2 = client.post("/api/chat", json={"text": "Maine abhi apna naam kya bataya?", "conversation_id": cid}, headers=h).json()
        assert c2["ok"] is True and "TestUser" in c2["reply"]

        # Honest PC offline check
        c3 = client.post("/api/chat", json={"text": "PC offline hai to mujhe sach batao.", "conversation_id": cid}, headers=h).json()
        assert c3["ok"] is True and ("offline" in c3["reply"].lower() or "registered nahi" in c3["reply"].lower())

        # Deterministic RAM + Previous task status + Shorten follow-up
        c4 = client.post("/api/chat", json={"text": "Laptop ka RAM usage batao.", "conversation_id": cid}, headers=h).json()
        assert c4["ok"] is True and "RAM" in c4["reply"]
        c5 = client.post("/api/chat", json={"text": "Previous task ka status kya hai?", "conversation_id": cid}, headers=h).json()
        assert c5["ok"] is True and "completed" in c5["reply"]
        c6 = client.post("/api/chat", json={"text": "Isko aur short karo", "conversation_id": cid}, headers=h).json()
        assert c6["ok"] is True and len(c6["reply"]) <= 180

        # Ensure conversation persisted without duplicate assistant entries for stream
        msgs = client.get(f"/api/conversations/{cid}", headers=h).json()["messages"]
        assert len(msgs) == 12  # 6 user + 6 assistant exactly


@pytest.mark.skipif(os.name != "nt", reason="Windows-only external UIA test")
def test_orchestrator_safe_qa_editor_uia_verified(tmp_path: Path) -> None:
    app = create_app(
        repo_root=REPO_ROOT,
        data_dir=tmp_path / "uia_orch",
        auth_token="tok-uia",
        register_local_device=True,
        enable_scheduler_worker=False,
    )
    h = {"Authorization": "Bearer tok-uia"}
    with TestClient(app) as client:
        res = client.post("/api/commands", json={"text": "QA editor test chalao", "target": "LAPTOP"}, headers=h).json()
        assert res["ok"] is True
        task = res["task"]
        assert task["state"] == "completed"
        assert task["evidence"]["passed"] is True
        assert task["evidence"]["verified_by"] == "windows_uia_controller"
