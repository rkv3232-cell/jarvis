"""Unified STT & TTS provider registry reporting truthful readiness without leaking secrets."""

from __future__ import annotations

from typing import Any, Optional

from voice.adapters.cloud_tts_stubs import EdgeTTSOptInAdapter, SarvamTTSAdapter
from voice.adapters.stt_adapters import GroqWhisperSTTAdapter, SarvamSTTAdapter, WindowsSapiSTTAdapter
from voice.adapters.windows_sapi_tts import WindowsSapiTTSAdapter
from voice.stt_base import BaseSTTAdapter
from voice.tts_base import BaseTTSAdapter


class VoiceProviderRegistry:
    def __init__(
        self,
        *,
        stt_adapters: Optional[list[BaseSTTAdapter]] = None,
        tts_adapters: Optional[list[BaseTTSAdapter]] = None,
        secret_store: Any = None,
    ) -> None:
        self._secret_store = secret_store
        groq_key = None
        groq_stt_free_verified = False
        if secret_store is not None:
            try:
                groq_key = secret_store.get_key("groq_cloud")
                meta = secret_store.read_meta().get("groq_cloud") or {}
                # Only treat Groq STT as zero-cost verified when explicitly flagged free-tier verified in vault meta.
                groq_stt_free_verified = bool(groq_key and meta.get("free_tier_only", True) and meta.get("stt_free_verified", False))
            except Exception:
                groq_key = None
                groq_stt_free_verified = False

        stt_list = stt_adapters or [
            GroqWhisperSTTAdapter(api_key=groq_key, zero_cost_verified=groq_stt_free_verified),
            SarvamSTTAdapter(),
            WindowsSapiSTTAdapter(),
        ]
        tts_list = tts_adapters or [
            WindowsSapiTTSAdapter(),
            EdgeTTSOptInAdapter(enabled=False),
            SarvamTTSAdapter(),
        ]
        self.stt: dict[str, BaseSTTAdapter] = {a.provider_id: a for a in stt_list}
        self.tts: dict[str, BaseTTSAdapter] = {a.provider_id: a for a in tts_list}

    def get_stt(self, provider_id: str) -> Optional[BaseSTTAdapter]:
        return self.stt.get(provider_id)

    def get_tts(self, provider_id: str) -> Optional[BaseTTSAdapter]:
        return self.tts.get(provider_id)

    def list_stt_statuses(self) -> list[dict]:
        return [a.status() for a in self.stt.values()]

    def list_tts_statuses(self) -> list[dict]:
        return [a.status() for a in self.tts.values()]

    def list_voices(self, tts_provider_id: str = "windows_sapi_tts") -> list[dict]:
        adapter = self.tts.get(tts_provider_id)
        if adapter is None:
            return []
        return [v.to_dict() for v in adapter.list_voices()]
