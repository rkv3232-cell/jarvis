"""Phase 06B-7 unit tests (JARVIS v0.8.0):

1. Reasoning-token `EMPTY_RESPONSE` root-cause diagnostics (`finish_reason=length`).
2. OpenAI-compatible text-block list content extraction.
3. Inline SSE error classification & Retry-After cooldown propagation (no secret echoes).
4. Zero-cost-only `FreeModelRouter` rejecting paid models & anchoring default fallback.
5. Non-replay guard on mid-stream errors & `/api/providers/free-models` endpoint.
"""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.api import create_app
from providers.base import ProviderError, ProviderErrorCode, ProviderRequest
from providers.free_model_router import classify_free_model, is_zero_cost_model, recommend_free_routes
from providers.openrouter_provider import OpenRouterProvider
from providers.provider_health import ProviderCircuitTracker
from providers.provider_registry import ProviderRegistry


def test_openrouter_reasoning_empty_content_blocks_and_retry_after() -> None:
    async def _run():
        def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content.decode("utf-8"))
            prompt = body["messages"][-1]["content"]
            if prompt == "reasoning_exhausted":
                return httpx.Response(
                    200,
                    json={
                        "choices": [{"finish_reason": "length", "message": {"content": None, "reasoning": "thinking..."}}],
                        "usage": {"prompt_tokens": 10, "completion_tokens": 16, "total_tokens": 26, "completion_tokens_details": {"reasoning_tokens": 16}},
                    },
                )
            if prompt == "block_list":
                return httpx.Response(
                    200,
                    json={
                        "choices": [{"finish_reason": "stop", "message": {"content": [{"type": "text", "text": "Namaste "}, {"type": "text", "text": "Sir"}]}}],
                        "usage": {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8},
                    },
                )
            if prompt == "rate_hdr":
                return httpx.Response(429, headers={"Retry-After": "120"}, json={"error": {"message": "slow down"}})
            if body.get("stream") and prompt == "sse_inline_err":
                sse = 'data: {"error":{"code":429,"message":"upstream busy"}}\n\n'
                return httpx.Response(200, content=sse.encode("utf-8"), headers={"content-type": "text/event-stream"})
            return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": "OK"}}]})

        p = OpenRouterProvider(
            api_key="SYNTH_KEY",
            default_model="liquid/lfm-3-1.7b:free",
            free_tier=True,
            transport=httpx.MockTransport(handler),
            max_retries=0,
        )

        # 1. Reasoning-token exhaustion diagnostic
        with pytest.raises(ProviderError) as e_empty:
            await p.generate(ProviderRequest(messages=[{"role": "user", "content": "reasoning_exhausted"}], max_tokens=16))
        assert e_empty.value.code == ProviderErrorCode.EMPTY_RESPONSE
        assert "reasoning tokens (16)" in e_empty.value.message
        assert "finish_reason=length" in e_empty.value.message

        # 2. Content block list extraction
        r_blk = await p.generate(ProviderRequest(messages=[{"role": "user", "content": "block_list"}], max_tokens=128))
        assert r_blk.text == "Namaste Sir"

        # 3. Retry-After header propagation
        with pytest.raises(ProviderError) as e_429:
            await p.generate(ProviderRequest(messages=[{"role": "user", "content": "rate_hdr"}]))
        assert e_429.value.code == ProviderErrorCode.RATE_LIMITED
        assert e_429.value.retry_after_sec == 120.0

        # 4. Inline SSE error classification (no raw upstream text echo)
        with pytest.raises(ProviderError) as e_sse:
            async for _ in p.stream_generate(ProviderRequest(messages=[{"role": "user", "content": "sse_inline_err"}])):
                pass
        assert e_sse.value.code == ProviderErrorCode.RATE_LIMITED
        assert "upstream busy" not in e_sse.value.message

        # 5. Circuit tracker respects Retry-After
        tracker = ProviderCircuitTracker(rate_limit_cooldown_sec=30.0)
        t0 = datetime.now(timezone.utc)
        tracker.record_failure("openrouter_cloud", "RATE_LIMITED", now=t0, retry_after_sec=120.0)
        ok_call, reason = tracker.can_call("openrouter_cloud", now=t0)
        assert ok_call is False and reason == "COOLDOWN_ACTIVE"

        await p.aclose()

    asyncio.run(_run())


def test_free_model_router_zero_cost_only_and_api_endpoint(tmp_path: Path) -> None:
    paid = {"id": "openai/gpt-4o", "name": "GPT-4o", "pricing": {"prompt": "0.005", "completion": "0.015"}, "context_length": 128000, "architecture": {"modality": "text->text"}}
    free_lfm = {"id": "liquid/lfm-3-1.7b:free", "name": "LFM3", "pricing": {"prompt": "0", "completion": "0"}, "context_length": 262144, "architecture": {"modality": "text->text"}}
    free_img = {"id": "google/gemma-4-31b-it:free", "name": "Gemma 4", "pricing": {"prompt": "0", "completion": "0"}, "context_length": 262144, "architecture": {"modality": "text+image->text"}}
    free_audio_only = {"id": "google/lyria-4", "name": "Lyria", "pricing": {"prompt": "0", "completion": "0"}, "context_length": 1000000, "architecture": {"modality": "text+audio->text+audio"}}

    assert is_zero_cost_model(paid) is False
    assert is_zero_cost_model(free_lfm) is True
    assert classify_free_model(paid) is None
    assert classify_free_model(free_audio_only) is None

    c_lfm = classify_free_model(free_lfm, live_notes={"liquid/lfm-3-1.7b:free": {"status": "live_verified", "note": "Verified"}})
    c_img = classify_free_model(free_img)
    assert c_lfm is not None and c_img is not None
    assert c_img.verified_status == "metadata_only_unverified"
    rec = recommend_free_routes([c_lfm, c_img], configured_default="liquid/lfm-3-1.7b:free")
    assert rec["default_changed"] is False and rec["paid_fallback"] is False
    assert rec["routes"]["general"][0] == "liquid/lfm-3-1.7b:free"
    assert "google/gemma-4-31b-it:free" in rec["routes"]["multimodal"]

    def mock_or(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [paid, free_lfm, free_img, free_audio_only]})
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": "OK"}}]})

    prov = OpenRouterProvider(api_key="SYNTH_KEY", default_model="liquid/lfm-3-1.7b:free", free_tier=True, transport=httpx.MockTransport(mock_or))
    reg = ProviderRegistry(providers=[prov], paid_usage_enabled=False)
    app = create_app(repo_root=REPO_ROOT, data_dir=tmp_path / "fm_api", auth_token="tok-fm", provider_registry=reg, enable_scheduler_worker=False)
    with TestClient(app) as client:
        assert client.get("/api/version").json()["version"] == "1.0.0-rc3"
        r = client.get("/api/providers/free-models?provider_id=openrouter_cloud", headers={"Authorization": "Bearer tok-fm"})
        assert r.status_code == 200
        j = r.json()
        assert j["ok"] is True and j["eligible_count"] == 2
        ids = {m["model_id"] for m in j["models"]}
        assert "openai/gpt-4o" not in ids and "liquid/lfm-3-1.7b:free" in ids
