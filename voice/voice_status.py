"""Sanitized voice subsystem status summary."""

from __future__ import annotations

from typing import Any

from voice.provider_registry import VoiceProviderRegistry


def build_voice_status(registry: VoiceProviderRegistry, *, active_turn_id: int = 0) -> dict[str, Any]:
    stt_rows = registry.list_stt_statuses()
    tts_rows = registry.list_tts_statuses()
    live_stt_ready = any(r.get("readiness") == "READY_VERIFIED" for r in stt_rows)
    sapi_ready = any(r.get("provider_id") == "windows_sapi_tts" and r.get("available") for r in tts_rows)
    return {
        "mic_default": "OFF",
        "retain_raw_audio": False,
        "voice_cloning": "ON HOLD",
        "wake_word": "DISABLED_POLICY",
        "live_stt_status": "READY" if live_stt_ready else "BLOCKED",
        "tts_status": "SYSTEM_NATIVE_READY" if sapi_ready else "UNAVAILABLE",
        "default_tts_provider": "windows_sapi_tts" if sapi_ready else "none",
        "active_turn_id": active_turn_id,
        "stt_providers": stt_rows,
        "tts_providers": tts_rows,
        "voices": registry.list_voices("windows_sapi_tts"),
    }
