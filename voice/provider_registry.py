"""Unified STT & TTS provider registry reporting truthful readiness without leaking secrets."""

from __future__ import annotations

from typing import Optional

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
    ) -> None:
        stt_list = stt_adapters or [
            SarvamSTTAdapter(),
            GroqWhisperSTTAdapter(),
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
