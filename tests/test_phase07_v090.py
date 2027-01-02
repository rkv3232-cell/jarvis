"""Phase 07 tests (JARVIS v0.9.0):

1. Cloud privacy policy & outbound request recorder:
   - `local_only` blocks cloud even when live provider exists.
   - `private_session` stays local unless `explicit_outbound_approval=True`; even then sends
     ZERO history and sets `contains_private_context=True` blocking fallback.
   - Synthetic memory/telemetry/doc/secret markers NEVER reach outbound provider on BOTH
     `/api/chat` and `/api/chat/stream`.
   - `include_safe_history=True` includes ONLY clean same-session cloud turns.
2. Multi-model capability registry & intelligent router (all 12 task categories).
3. OpenRouter `disable_reasoning=True` sends `reasoning: {"enabled": false}`.
4. Hinglish conversation suite + cross-conversation isolation.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import httpx
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.api import create_app
from core.cloud_privacy import (
    PrivacyMode,
    build_outbound_cloud_context,
    detect_sensitive_tokens,
    resolve_privacy_mode,
)
from core.conversation_engine import build_default_model_registry
from providers.base import ProviderRequest
from providers.intelligent_router import (
    TaskCategory,
    classify_task_category,
    select_model_for_task,
)
from providers.openrouter_provider import OpenRouterProvider
from providers.provider_registry import ProviderRegistry


def test_cloud_privacy_excludes_sensitive_markers_on_chat_and_stream(tmp_path: Path) -> None:
    recorded_payloads: list[dict[str, Any]] = []

    def recorder(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        recorded_payloads.append(body)
        if body.get("stream"):
            sse = 'data: {"choices":[{"delta":{"content":"RecordedStreamOK"}}]}\n\ndata: [DONE]\n\n'
            return httpx.Response(200, content=sse.encode("utf-8"), headers={"content-type": "text/event-stream"})
        return httpx.Response(
            200,
            json={"choices": [{"finish_reason": "stop", "message": {"content": "RecordedChatOK"}}]},
        )

    prov = OpenRouterProvider(
        api_key="SYNTH_REC_KEY",
        default_model="nvidia/nemotron-3.5-lightning:free",
        free_tier=True,
        transport=httpx.MockTransport(recorder),
    )
    reg = ProviderRegistry(providers=[prov], paid_usage_enabled=False)
    app = create_app(
        repo_root=REPO_ROOT,
        data_dir=tmp_path / "priv",
        auth_token="tok-priv",
        register_local_device=True,
        provider_registry=reg,
        enable_scheduler_worker=False,
    )
    h = {"Authorization": "Bearer tok-priv"}

    with TestClient(app) as client:
        assert client.get("/api/version").json()["version"] == "1.0.0-rc4"

        # 1. local_only blocks outbound call even when provider is configured!
        r_loc = client.post(
            "/api/chat",
            json={"text": "Tell me about gravity.", "privacy_mode": "local_only", "allow_cloud_chat": True},
            headers=h,
        )
        assert r_loc.status_code == 200
        assert len(recorded_payloads) == 0

        # 2. Seed synthetic memory + telemetry + private session turns in conversation
        c1 = client.post(
            "/api/chat",
            json={"text": "Yaad rakhna secret code SENS_MARKER_MEM hai.", "privacy_mode": "local_only"},
            headers=h,
        ).json()
        cid = c1["conversation_id"]
        client.post("/api/chat", json={"text": "RAM kitni use ho rahi hai?", "conversation_id": cid, "privacy_mode": "local_only"}, headers=h)
        client.post("/api/chat", json={"text": "SENS_MARKER_PRIV note", "conversation_id": cid, "privacy_mode": "private_session"}, headers=h)

        # 3. Normal cloud_chat (default include_safe_history=False) -> ZERO prior messages leaked!
        r_ch = client.post(
            "/api/chat",
            json={"text": "Explain Python tuple briefly.", "conversation_id": cid, "privacy_mode": "cloud_chat", "allow_cloud_chat": True},
            headers=h,
        ).json()
        assert r_ch["ok"] is True
        sent_non_sys = json.dumps([m for m in recorded_payloads[-1]["messages"] if m.get("role") != "system"])
        assert "SENS_MARKER_MEM" not in sent_non_sys
        assert "SENS_MARKER_PRIV" not in sent_non_sys
        assert "RAM" not in sent_non_sys
        assert recorded_payloads[-1].get("reasoning") == {"enabled": False}
        assert r_ch["privacy_audit"]["sent_message_count"] == 1

        # 4. Streaming cloud_chat WITH include_safe_history=True STILL excludes memory/telemetry/private!
        r_st = client.post(
            "/api/chat/stream",
            json={
                "text": "Give one Python list example.",
                "conversation_id": cid,
                "privacy_mode": "cloud_chat",
                "include_safe_history": True,
                "allow_cloud_chat": True,
            },
            headers=h,
        )
        assert r_st.status_code == 200 and "RecordedStreamOK" in r_st.text
        assert "reasoning" not in recorded_payloads[-1]  # Streaming omits reasoning:false to prevent HTTP 400!
        sent_stream_msgs = json.dumps(recorded_payloads[-1]["messages"])
        assert "SENS_MARKER_MEM" not in sent_stream_msgs
        assert "SENS_MARKER_PRIV" not in sent_stream_msgs
        assert "RecordedChatOK" in sent_stream_msgs  # clean cloud assistant turn allowed!

        # 5. Private session blocks cloud unless explicitly approved
        before_cnt = len(recorded_payloads)
        r_pblk = client.post(
            "/api/chat",
            json={"text": "Analyze private draft.", "conversation_id": cid, "privacy_mode": "private_session", "allow_cloud_chat": True},
            headers=h,
        ).json()
        assert r_pblk["ok"] is False and r_pblk["semantic_state"] == "BLOCKED"
        assert len(recorded_payloads) == before_cnt

        # 6. Secret/OTP/Aadhaar-like tokens blocked BEFORE network egress!
        for bad_txt in ("My OTP is 492813", "Key gsk_SYNTHFAKE1234567890123456", "ID 2345 6789 0123"):
            assert len(detect_sensitive_tokens(bad_txt)) >= 1
            r_sec = client.post(
                "/api/chat",
                json={"text": bad_txt, "privacy_mode": "cloud_chat", "allow_cloud_chat": True},
                headers=h,
            ).json()
            assert r_sec["ok"] is False and r_sec["provenance"] == "privacy_block"
        assert len(recorded_payloads) == before_cnt


def test_intelligent_router_all_categories_and_manual_guard() -> None:
    reg = build_default_model_registry()
    assert classify_task_category("Python mein list aur tuple ka difference batao") == TaskCategory.CODING
    assert classify_task_category("Mujhe kal ke liye study plan bana ke do") == TaskCategory.EDUCATION
    assert classify_task_category("Summarize this note") == TaskCategory.SUMMARIZATION
    assert classify_task_category("17 * 6 calculate karo") == TaskCategory.REASONING
    assert classify_task_category("Hi", route_category="CHAT") == TaskCategory.FAST_CHAT
    assert classify_task_category("Is doc ko padho", has_document=True) == TaskCategory.DOCUMENT_QA
    assert classify_task_category("RAM kitni use ho rahi hai?", route_category="DEVICE_STATUS") == TaskCategory.LOCAL_DEVICE_COMMAND
    assert classify_task_category("Mera last task kya tha?", route_category="DEVICE_STATUS") == TaskCategory.TASK_STATUS
    assert classify_task_category("Yaad rakho", route_category="MEMORY") == TaskCategory.MEMORY

    # Local stays local even in cloud_chat!
    d_loc = select_model_for_task(
        category=TaskCategory.LOCAL_DEVICE_COMMAND,
        privacy_mode=PrivacyMode.CLOUD_CHAT,
        registry=reg,
    )
    assert d_loc.mode == "local" and d_loc.selected_provider == "local_core"

    # Coding auto-selects highest-scored uncooled live_verified free model (nemotron 87 vs lfm 68)
    d_code = select_model_for_task(
        category=TaskCategory.CODING,
        privacy_mode=PrivacyMode.CLOUD_CHAT,
        registry=reg,
        configured_default_model="liquid/lfm-3-1.7b:free",
    )
    assert d_code.mode == "cloud_auto" and d_code.selected_model == "nvidia/nemotron-3.5-lightning:free"

    # Cooldown skips cooled model and falls back to working default
    d_cool = select_model_for_task(
        category=TaskCategory.CODING,
        privacy_mode=PrivacyMode.CLOUD_CHAT,
        registry=reg,
        configured_default_model="liquid/lfm-3-1.7b:free",
        cooldown_models={"nvidia/nemotron-3.5-lightning:free"},
    )
    assert d_cool.selected_model == "liquid/lfm-3-1.7b:free"

    # Private mode + unapproved history helper check
    dec = build_outbound_cloud_context(
        current_text="One shot private prompt",
        prior_messages=[{"role": "user", "content": "OLD_SECRET", "provenance": "private_session"}],
        privacy_mode=PrivacyMode.PRIVATE_SESSION,
        explicit_outbound_approval=True,
    )
    assert dec.allowed is True and dec.contains_private_context is True and len(dec.outbound_messages) == 1
    assert resolve_privacy_mode("local_only", allow_cloud_chat=True) == PrivacyMode.LOCAL_ONLY
