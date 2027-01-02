"""Sanitized voice subsystem status summary with explicit readiness badges (v1.0.0-rc2)."""

from __future__ import annotations

from typing import Any

from voice.provider_registry import VoiceProviderRegistry


def build_voice_status(registry: VoiceProviderRegistry, *, active_turn_id: int = 0) -> dict[str, Any]:
    stt_rows = registry.list_stt_statuses()
    tts_rows = registry.list_tts_statuses()
    ready_stt = [r for r in stt_rows if r.get("readiness") == "READY_VERIFIED"]
    sapi_row = next((r for r in tts_rows if r.get("provider_id") == "windows_sapi_tts" and r.get("available")), None)
    cloud_tts_ready = any(r.get("is_cloud_provider") and r.get("available") and r.get("zero_cost_verified") for r in tts_rows)
    hindi_voices = int((sapi_row or {}).get("hindi_voices") or 0)

    readiness_flags: list[str] = []
    if sapi_row:
        readiness_flags.append("SYSTEM_NATIVE_READY")
    if cloud_tts_ready:
        readiness_flags.append("CLOUD_TTS_READY")
    if hindi_voices == 0 and not cloud_tts_ready:
        readiness_flags.append("HINDI_VOICE_UNAVAILABLE")
    if not ready_stt:
        readiness_flags.append("STT_UNAVAILABLE")

    default_stt = ready_stt[0]["provider_id"] if ready_stt else "groq_whisper_stt"

    return {
        "mic_default": "OFF",
        "retain_raw_audio": False,
        "voice_cloning": "ON HOLD",
        "wake_word": "DISABLED_POLICY",
        "live_stt_status": "READY" if ready_stt else "BLOCKED",
        "default_stt_provider": default_stt,
        "tts_status": "SYSTEM_NATIVE_READY" if sapi_row else "UNAVAILABLE",
        "cloud_tts_ready": cloud_tts_ready,
        "hindi_voices_installed": hindi_voices,
        "readiness_flags": readiness_flags,
        "default_tts_provider": "windows_sapi_tts" if sapi_row else "none",
        "active_turn_id": active_turn_id,
        "stt_providers": stt_rows,
        "tts_providers": tts_rows,
        "voices": registry.list_voices("windows_sapi_tts"),
    }
