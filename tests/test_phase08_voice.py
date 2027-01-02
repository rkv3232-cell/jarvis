"""Phase 08 tests (JARVIS v1.0.0-rc1):
Voice subsystem contracts, WAV validation, RMS envelope extraction, speech formatter
(Markdown/emoji/code/table/URL/secret redaction), strict voice privacy gates,
mocked Sarvam/Groq STT HTTP adapters (zero live paid calls), REAL OS-native
Windows SAPI WAV synthesis, monotonic push-to-interrupt cancellation, unified
transcript -> ConversationEngine routing, and Bearer-protected /api/voice/* endpoints.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import sys
import tempfile
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.api import create_app
from core.cloud_privacy import PrivacyMode
from core.conversation_engine import ConversationEngine
from voice.adapters.stt_adapters import (
    GroqWhisperSTTAdapter,
    SarvamSTTAdapter,
    normalize_hinglish_transcript,
)
from voice.adapters.windows_sapi_tts import WindowsSapiTTSAdapter
from voice.audio_validation import extract_rms_envelope, make_synthetic_wav, validate_wav_audio
from voice.cancellation import VoiceCancellationRegistry
from voice.speech_formatter import format_for_speech
from voice.voice_privacy import evaluate_audio_egress
from voice.voice_service import VoiceService


def test_wav_validation_accepts_speech_like_and_rejects_bad_inputs() -> None:
    good = make_synthetic_wav(duration_sec=1.0, amplitude=0.35)
    vr = validate_wav_audio(good)
    assert vr.valid is True
    assert vr.is_silent is False
    assert vr.rms_level > 0.1
    env, dur = extract_rms_envelope(good, fps=20)
    assert dur >= 0.9
    assert len(env) >= 15
    assert max(env) > 0.2

    # Empty
    assert validate_wav_audio(b"").valid is False
    assert validate_wav_audio(b"").error_code == "EMPTY_AUDIO"
    # Corrupt
    assert validate_wav_audio(b"not-a-wav-file").valid is False
    assert validate_wav_audio(b"not-a-wav-file").error_code == "INVALID_AUDIO_FORMAT"
    # Oversized (>2MB)
    assert validate_wav_audio(b"R" * (2 * 1024 * 1024 + 5)).error_code == "AUDIO_TOO_LARGE"
    # Too short
    assert validate_wav_audio(make_synthetic_wav(duration_sec=0.05)).error_code == "AUDIO_TOO_SHORT"
    # Silent
    sil = validate_wav_audio(make_synthetic_wav(duration_sec=0.8, amplitude=0.0))
    assert sil.valid is False
    assert sil.is_silent is True
    assert sil.error_code == "SILENCE_DETECTED"


def test_speech_formatter_strips_markdown_emoji_urls_and_redacts_secrets() -> None:
    fake_or_key = "sk-or-" + "v1-" + ("x9y8" * 8)
    raw = (
        "## System Report 🚀✅\n\n"
        "Aapka **CPU** 12% aur **RAM** 55% use ho rahi hai (16 GB, 420 ms).\n"
        "| Key | Val |\n| --- | --- |\n| API | OK |\n"
        "```python\nprint('secret')\n```\n"
        f"Visit https://example.com/docs and check token {fake_or_key} "
        "plus OTP 482910 and Aadhaar 2345 6789 0123."
    )
    spoken, redacted = format_for_speech(raw, short_summary=False)
    assert redacted is True
    assert "🚀" not in spoken and "✅" not in spoken
    assert "##" not in spoken and "**" not in spoken
    assert "https://example.com" not in spoken
    assert "sk-or-v1-" not in spoken
    assert "482910" not in spoken
    assert "2345 6789 0123" not in spoken
    assert "print('secret')" not in spoken
    assert "sensitive data detected" in spoken.lower()
    assert "bolkar nahi padha" in spoken.lower()

    short, _ = format_for_speech("Pehla sentence. Dusra sentence. Teesra sentence. Chautha sentence.", short_summary=True)
    assert len(short) <= 230
    assert "Pehla sentence." in short


def test_voice_privacy_requires_explicit_audio_consent() -> None:
    # local_only blocks cloud audio even if explicit consent passed
    d1 = evaluate_audio_egress(
        privacy_mode=PrivacyMode.LOCAL_ONLY,
        provider_id="sarvam_stt",
        is_cloud_provider=True,
        explicit_audio_consent=True,
    )
    assert d1.allowed is False and d1.code == "CLOUD_AUDIO_DISABLED_LOCAL_ONLY"

    # cloud_chat (text!) does NOT grant cloud audio upload permission
    d2 = evaluate_audio_egress(
        privacy_mode=PrivacyMode.CLOUD_CHAT,
        provider_id="sarvam_stt",
        is_cloud_provider=True,
        explicit_audio_consent=False,
    )
    assert d2.allowed is False and d2.code == "AUDIO_UPLOAD_CONSENT_REQUIRED"

    # cloud_chat + explicit_audio_consent allows cloud STT
    d3 = evaluate_audio_egress(
        privacy_mode=PrivacyMode.CLOUD_CHAT,
        provider_id="sarvam_stt",
        is_cloud_provider=True,
        explicit_audio_consent=True,
    )
    assert d3.allowed is True

    # private_session blocks cloud audio unless one_shot_private_approval=True
    d4 = evaluate_audio_egress(
        privacy_mode=PrivacyMode.PRIVATE_SESSION,
        provider_id="sarvam_stt",
        is_cloud_provider=True,
        explicit_audio_consent=True,
        one_shot_private_approval=False,
    )
    assert d4.allowed is False and d4.code == "PRIVATE_SESSION_AUDIO_BLOCKED"

    # OS-native local TTS always allowed locally without cloud egress
    d5 = evaluate_audio_egress(
        privacy_mode=PrivacyMode.LOCAL_ONLY,
        provider_id="windows_sapi_tts",
        is_cloud_provider=False,
        explicit_audio_consent=False,
    )
    assert d5.allowed is True


def test_hinglish_transcript_normalization() -> None:
    assert normalize_hinglish_transcript("  jarvis   rem kitni hai  ") == "jarvis rem kitni hai"
    assert normalize_hinglish_transcript("raj   pc\ton  karo") == "raj pc on karo"


def test_mocked_stt_adapters_success_402_and_timeout() -> None:
    wav = make_synthetic_wav(duration_sec=0.7, amplitude=0.3)

    # 1. Sarvam success (mock HTTP transport — zero live paid calls!)
    def _ok_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"transcript": "jarvis laptop ki rem kitni hai", "language_code": "hi-IN"})

    sarvam_ok = SarvamSTTAdapter(
        api_key="SYNTH_KEY",
        zero_cost_verified=True,
        transport=httpx.MockTransport(_ok_handler),
    )
    r_ok = asyncio.run(sarvam_ok.transcribe(wav, language_hint="hi-IN"))
    assert r_ok.ok is True
    assert r_ok.normalized_text == "jarvis laptop ki rem kitni hai"

    # 2. Sarvam HTTP 402 credits exhausted -> honest QUOTA_EXHAUSTED error
    def _402_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(402, json={"error": "insufficient credits"})

    sarvam_402 = SarvamSTTAdapter(
        api_key="SYNTH_KEY",
        zero_cost_verified=True,
        transport=httpx.MockTransport(_402_handler),
    )
    r_402 = asyncio.run(sarvam_402.transcribe(wav))
    assert r_402.ok is False and r_402.error_code == "QUOTA_EXHAUSTED"

    # 3. Unverified credits fail closed BEFORE network call (transport=None)
    sarvam_unv = SarvamSTTAdapter(
        api_key="SYNTH_KEY",
        zero_cost_verified=False,
        transport=None,
    )
    r_unv = asyncio.run(sarvam_unv.transcribe(wav))
    assert r_unv.ok is False and r_unv.error_code == "COST_UNVERIFIED_BLOCKED"

    # 4. Groq Whisper mocked success & timeout
    groq_ok = GroqWhisperSTTAdapter(
        api_key="SYNTH_GROQ",
        zero_cost_verified=True,
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"text": "namaste jarvis", "language": "hi"})),
    )
    rg = asyncio.run(groq_ok.transcribe(wav))
    assert rg.ok is True and rg.text == "namaste jarvis"

    def _timeout(req: httpx.Request) -> httpx.Response:
        raise httpx.TimeoutException("timed out")

    groq_to = GroqWhisperSTTAdapter(
        api_key="SYNTH_GROQ",
        zero_cost_verified=True,
        transport=httpx.MockTransport(_timeout),
    )
    rt = asyncio.run(groq_to.transcribe(wav, timeout_sec=1.0))
    assert rt.ok is False and rt.error_code == "STT_TIMEOUT"


def test_cancellation_registry_blocks_stale_turns() -> None:
    reg = VoiceCancellationRegistry()
    t1 = reg.start_turn()
    assert reg.is_cancelled(t1) is False
    t2 = reg.start_turn()
    assert reg.is_cancelled(t1) is True
    assert reg.is_cancelled(t2) is False
    reg.cancel_active()
    assert reg.is_cancelled(t2) is True


@pytest.mark.skipif(os.name != "nt", reason="Windows SAPI requires Windows OS")
def test_real_windows_sapi_tts_generates_wav_and_real_rms_envelope() -> None:
    adapter = WindowsSapiTTSAdapter()
    voices = adapter.list_voices()
    assert len(voices) >= 1, "Expected at least 1 installed Windows SAPI voice"
    res = asyncio.run(adapter.synthesize("Namaste Sir, JARVIS voice test successful."))
    assert res.ok is True, f"Windows SAPI failed: {res.error_code} {res.message}"
    assert res.provider_id == "windows_sapi_tts"
    assert res.supports_real_waveform is True
    assert res.audio_bytes[:4] == b"RIFF"
    assert res.duration_sec > 0.5
    assert len(res.amplitude_envelope) >= 5
    assert max(res.amplitude_envelope) > 0.05


def test_voice_api_endpoints_auth_privacy_and_real_tts() -> None:
    with tempfile.TemporaryDirectory() as td:
        token = "TOK_SYNTH_PHASE08_TEST"
        app = create_app(
            repo_root=REPO_ROOT,
            data_dir=Path(td),
            auth_token=token,
            register_local_device=True,
            enable_scheduler_worker=False,
        )
        with TestClient(app) as client:
            hdrs = {"Authorization": f"Bearer {token}"}

            # 1. Version bumped to 1.0.0-rc1
            assert client.get("/api/version").json()["version"] == "1.0.0-rc2"

            # 2. Unauthenticated rejected
            assert client.get("/api/voice/status").status_code == 401

            # 3. Authenticated voice status reports honest locks
            st = client.get("/api/voice/status", headers=hdrs).json()
            assert st["mic_default"] == "OFF"
            assert st["retain_raw_audio"] is False
            assert st["voice_cloning"] == "ON HOLD"
            assert st["wake_word"] == "DISABLED_POLICY"
            assert st["live_stt_status"] == "BLOCKED"

            # 4. Transcribe blocked under local_only even with valid audio
            wav_b64 = base64.b64encode(make_synthetic_wav(duration_sec=0.8, amplitude=0.35)).decode("ascii")
            tr = client.post(
                "/api/voice/transcribe",
                headers=hdrs,
                json={"audio_base64": wav_b64, "privacy_mode": "local_only", "explicit_audio_consent": False},
            ).json()
            assert tr["ok"] is False and tr["error_code"] == "CLOUD_AUDIO_DISABLED_LOCAL_ONLY"

            # 5. Transcribe blocked under cloud_chat when explicit_audio_consent=False
            tr2 = client.post(
                "/api/voice/transcribe",
                headers=hdrs,
                json={"audio_base64": wav_b64, "privacy_mode": "cloud_chat", "explicit_audio_consent": False},
            ).json()
            assert tr2["ok"] is False and tr2["error_code"] == "AUDIO_UPLOAD_CONSENT_REQUIRED"

            # 6. text_only skips synthesis cleanly
            sp_skip = client.post(
                "/api/voice/speak",
                headers=hdrs,
                json={"text": "Hello Sir", "output_mode": "text_only"},
            ).json()
            assert sp_skip["ok"] is True and sp_skip["skipped"] is True

            # 7. Real OS-native TTS speak endpoint (Windows)
            if os.name == "nt":
                sp = client.post(
                    "/api/voice/speak",
                    headers=hdrs,
                    json={"text": "Status OK. OTP 991122 hidden.", "output_mode": "short_summary"},
                ).json()
                assert sp["ok"] is True
                assert sp["tts"]["redacted_sensitive"] is True
                assert "991122" not in sp["tts"]["spoken_text"]
                assert sp["tts"]["supports_real_waveform"] is True
                assert len(sp["tts"]["amplitude_envelope"]) >= 4
                assert len(sp["tts"]["audio_base64"]) > 100

            # 8. Cancel endpoint increments turn guard
            cn = client.post("/api/voice/cancel", headers=hdrs).json()
            assert cn["ok"] is True and cn["cancelled_turn_id"] >= 1
