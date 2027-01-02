"""Phase 09A tests (JARVIS v1.0.0-rc2):
Model-aware compact PromptBuilder, EMPTY_RESPONSE single buffered fallback (zero mid-stream retry),
OpenRouter reasoning.mandatory payload handling, Groq STT DPAPI/flag gating, enhanced speech formatter,
honest voice readiness badges, realistic voice conversation commands, and cloud-disabled operation.
"""

from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path
from typing import AsyncIterator

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.api import create_app
from core.prompt_builder import build_prompt
from providers.base import (
    BaseCloudProvider,
    ProviderCapabilities,
    ProviderError,
    ProviderErrorCode,
    ProviderRequest,
    ProviderResponse,
)
from providers.intelligent_router import TaskCategory
from providers.openrouter_provider import OpenRouterProvider
from providers.provider_registry import ProviderRegistry
from providers.secret_store import ProviderSecretStore
from voice.provider_registry import VoiceProviderRegistry
from voice.speech_formatter import format_for_speech
from voice.voice_status import build_voice_status


class _EmptyStreamFallbackProvider(BaseCloudProvider):
    provider_id = "openrouter_cloud"
    api_key_env = "OPENROUTER_API_KEY"
    model_env = "OPENROUTER_MODEL"

    def __init__(self, *, fail_mid_stream: bool = False) -> None:
        super().__init__(api_key="SYNTH_KEY", default_model="qa-empty-stream", free_tier=True, source_kind="qa_fixture")
        self.fail_mid_stream = fail_mid_stream
        self.generate_calls = 0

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
        return ["qa-empty-stream"]

    async def generate(self, request: ProviderRequest) -> ProviderResponse:
        self.generate_calls += 1
        return ProviderResponse(provider_id=self.provider_id, model="qa-empty-stream", text="Buffered fallback reply OK.")

    async def stream_generate(self, request: ProviderRequest) -> AsyncIterator[str]:
        if self.fail_mid_stream:
            yield "Partial chunk "
            raise ProviderError(ProviderErrorCode.EMPTY_RESPONSE, "ended early", provider_id=self.provider_id)
        raise ProviderError(ProviderErrorCode.EMPTY_RESPONSE, "reasoning consumed budget", provider_id=self.provider_id)


def test_prompt_builder_compact_modes_and_reasoning_awareness() -> None:
    p_liq = build_prompt(category=TaskCategory.HINGLISH_CHAT, text="20 + 22 kitna hota hai?", model_id="liquid/lfm-3-1.7b:free")
    assert p_liq.reasoning_mandatory is True
    assert p_liq.prefer_buffered is False
    assert p_liq.char_count < 220, f"Expected ultra-compact prompt for mandatory reasoning, got {p_liq.char_count}"
    assert "Never fake" in p_liq.system_prompt
    assert "secrets" in p_liq.system_prompt

    p_nem = build_prompt(category=TaskCategory.CODING, text="Python list aur tuple", model_id="nvidia/nemotron-3.5-lightning:free")
    assert p_nem.reasoning_mandatory is False
    assert p_nem.prefer_buffered is False
    assert p_nem.mode == "coding"
    assert "code block" in p_nem.system_prompt.lower()
    assert "Never fake" in p_nem.system_prompt


def test_openrouter_payload_respects_mandatory_reasoning_metadata() -> None:
    p = OpenRouterProvider(api_key="SYNTH_OR", default_model="liquid/lfm-3-1.7b:free")
    req = ProviderRequest(messages=[{"role": "user", "content": "hi"}], disable_reasoning=True)
    # Mandatory reasoning model must NEVER receive reasoning:{enabled:false}
    pl_liq_ns = p._build_payload(req, stream=False)
    assert "reasoning" not in pl_liq_ns
    pl_liq_st = p._build_payload(req, stream=True)
    assert "reasoning" not in pl_liq_st

    # Optional reasoning model (nemotron) receives reasoning:{enabled:false} ONLY when stream=False
    req_nem = ProviderRequest(messages=[{"role": "user", "content": "hi"}], model="nvidia/nemotron-3.5-lightning:free", disable_reasoning=True)
    assert p._build_payload(req_nem, stream=False).get("reasoning") == {"enabled": False}
    assert "reasoning" not in p._build_payload(req_nem, stream=True)


def test_empty_response_single_buffered_fallback_and_no_midstream_retry() -> None:
    # 1. Zero visible chunks + EMPTY_RESPONSE -> honest buffered fallback
    p1 = _EmptyStreamFallbackProvider(fail_mid_stream=False)
    reg1 = ProviderRegistry(providers=[p1], paid_usage_enabled=False)
    req = ProviderRequest(messages=[{"role": "user", "content": "hi"}], disable_reasoning=True)

    async def _collect(reg):
        evs = []
        async for t, d in reg.stream_with_route(["openrouter_cloud"], req):
            evs.append((t, d))
        return evs

    evs1 = asyncio.run(_collect(reg1))
    assert p1.generate_calls == 1
    assert any(t == "delta" and d.get("delivery_mode") == "buffered_fallback" and "Buffered fallback" in d.get("text", "") for t, d in evs1)
    assert evs1[-1][0] == "done"

    # 2. Partial chunk already emitted -> MUST NOT call generate() fallback / duplicate output!
    p2 = _EmptyStreamFallbackProvider(fail_mid_stream=True)
    reg2 = ProviderRegistry(providers=[p2], paid_usage_enabled=False)
    evs2 = asyncio.run(_collect(reg2))
    assert p2.generate_calls == 0
    assert evs2[-1][0] == "error" and evs2[-1][1].get("mid_stream") is True


def test_speech_formatter_enhances_dates_times_units_and_keeps_redaction() -> None:
    spoken, red = format_for_speech("Update 2027-01-02 at 14:30: Wi-Fi OK, 60 FPS, 512 KB, 85% RAM.", short_summary=False)
    assert red is False
    assert "why-fye" in spoken
    assert "F P S" in spoken
    assert "K B" in spoken
    assert "85 percent" in spoken
    assert "14 30" in spoken
    assert "02 slash 01 slash 2027" in spoken


def test_groq_stt_vault_gating_and_honest_readiness_flags() -> None:
    with tempfile.TemporaryDirectory() as td:
        store = ProviderSecretStore(Path(td))
        store.set_key("groq_cloud", "TOK_SYNTH_GROQ_VAULT")
        # Without stt_free_verified=True -> MUST stay fail-closed (STT_UNAVAILABLE)
        reg_unv = VoiceProviderRegistry(secret_store=store)
        st_unv = build_voice_status(reg_unv)
        assert st_unv["live_stt_status"] == "BLOCKED"
        assert "STT_UNAVAILABLE" in st_unv["readiness_flags"]

        # With explicit free_tier_only + stt_free_verified=True -> READY
        store.update_meta("groq_cloud", {"stt_free_verified": True, "free_tier_only": True})
        reg_ok = VoiceProviderRegistry(secret_store=store)
        st_ok = build_voice_status(reg_ok)
        assert st_ok["live_stt_status"] == "READY"
        assert st_ok["default_stt_provider"] == "groq_whisper_stt"
        assert "STT_UNAVAILABLE" not in st_ok["readiness_flags"]
        if st_ok["hindi_voices_installed"] == 0:
            assert "HINDI_VOICE_UNAVAILABLE" in st_ok["readiness_flags"]


def test_auto_router_forwards_selected_model_to_provider_request() -> None:
    seen_models: list[str] = []
    seen_tokens: list[int] = []
    seen_buffered: list[bool] = []

    class _SpyProvider(BaseCloudProvider):
        provider_id = "openrouter_cloud"
        api_key_env = "OPENROUTER_API_KEY"
        model_env = "OPENROUTER_MODEL"

        def __init__(self) -> None:
            super().__init__(api_key="SYNTH_KEY", default_model="liquid/lfm-3-1.7b:free", free_tier=True, source_kind="qa_fixture")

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
            return ["liquid/lfm-3-1.7b:free", "nvidia/nemotron-3.5-lightning:free"]

        async def generate(self, request: ProviderRequest) -> ProviderResponse:
            seen_models.append(str(request.model or ""))
            seen_tokens.append(request.max_tokens)
            seen_buffered.append(bool(request.prefer_buffered))
            return ProviderResponse(provider_id=self.provider_id, model=str(request.model), text="Spy reply OK.")

        async def stream_generate(self, request: ProviderRequest) -> AsyncIterator[str]:
            seen_models.append(str(request.model or ""))
            seen_tokens.append(request.max_tokens)
            seen_buffered.append(bool(request.prefer_buffered))
            yield "Spy stream OK."

    with tempfile.TemporaryDirectory() as td:
        reg = ProviderRegistry(providers=[_SpyProvider()], paid_usage_enabled=False)
        token = "TOK_SYNTH_SPY"
        app = create_app(
            repo_root=REPO_ROOT,
            data_dir=Path(td),
            auth_token=token,
            register_local_device=True,
            provider_registry=reg,
            enable_scheduler_worker=False,
        )
        hdrs = {"Authorization": f"Bearer {token}"}
        with TestClient(app) as client:
            # CODING query in AUTO mode (manual_model omitted) should route & actually forward selected model!
            r = client.post(
                "/api/chat",
                headers=hdrs,
                json={"text": "Python list aur tuple explain karo", "privacy_mode": "cloud_chat", "allow_cloud_chat": True},
            ).json()
            assert r["ok"] is True
            assert seen_models == ["nvidia/nemotron-3.5-lightning:free"], f"Expected auto-routed model forwarded, got {seen_models}"
            assert seen_buffered == [False]
            assert seen_tokens == [512]


def test_realistic_local_voice_conversation_commands_cloud_disabled() -> None:
    with tempfile.TemporaryDirectory() as td:
        token = "TOK_SYNTH_P09A"
        app = create_app(repo_root=REPO_ROOT, data_dir=Path(td), auth_token=token, register_local_device=True, enable_scheduler_worker=False)
        hdrs = {"Authorization": f"Bearer {token}"}
        with TestClient(app) as client:
            assert client.get("/api/version").json()["version"] == "1.0.0-rc3"
            prompts = [
                "Hello Jarvis",
                "Tum kya kya kar sakte ho?",
                "Mere laptop ki RAM kitni use ho rahi hai?",
                "PC online hai kya?",
            ]
            cid = None
            for q in prompts:
                body = {"text": q, "allow_cloud_chat": False, "privacy_mode": "local_only"}
                if cid:
                    body["conversation_id"] = cid
                r = client.post("/api/chat", headers=hdrs, json=body).json()
                assert r.get("reply"), f"Empty reply for: {q}"
                cid = r.get("conversation_id") or cid
                if "RAM" in q:
                    assert "RAM" in r["reply"]
                if "PC online" in q:
                    assert "offline" in r["reply"].lower()
