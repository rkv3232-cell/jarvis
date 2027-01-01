"""Voice privacy guard extending Phase 07 PrivacyMode specifically for microphone audio egress."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from core.cloud_privacy import PrivacyMode


@dataclass(frozen=True)
class VoicePrivacyDecision:
    allowed: bool
    privacy_mode: PrivacyMode
    target_provider: str
    is_cloud_provider: bool
    code: str
    reason: str
    retain_raw_audio: bool = False  # NEVER permanently store raw audio by default!

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "privacy_mode": self.privacy_mode.value,
            "target_provider": self.target_provider,
            "is_cloud_provider": self.is_cloud_provider,
            "code": self.code,
            "reason": self.reason,
            "retain_raw_audio": self.retain_raw_audio,
        }


def evaluate_audio_egress(
    *,
    privacy_mode: PrivacyMode,
    provider_id: str,
    is_cloud_provider: bool,
    explicit_audio_consent: bool = False,
    one_shot_private_approval: bool = False,
) -> VoicePrivacyDecision:
    """Strict gate ensuring text cloud opt-in NEVER silently grants microphone audio upload permission."""
    if not is_cloud_provider:
        return VoicePrivacyDecision(
            allowed=True,
            privacy_mode=privacy_mode,
            target_provider=provider_id,
            is_cloud_provider=False,
            code="LOCAL_ALLOWED",
            reason="Local OS-native speech processing — zero audio leaves laptop.",
        )

    if privacy_mode == PrivacyMode.LOCAL_ONLY:
        return VoicePrivacyDecision(
            allowed=False,
            privacy_mode=privacy_mode,
            target_provider=provider_id,
            is_cloud_provider=True,
            code="CLOUD_AUDIO_DISABLED_LOCAL_ONLY",
            reason="Local Only mode active hai — audio cloud provider ko nahi bheja jayega.",
        )

    if privacy_mode == PrivacyMode.PRIVATE_SESSION and not one_shot_private_approval:
        return VoicePrivacyDecision(
            allowed=False,
            privacy_mode=privacy_mode,
            target_provider=provider_id,
            is_cloud_provider=True,
            code="PRIVATE_SESSION_AUDIO_BLOCKED",
            reason="Private Session mein audio local rahega jab tak explicit one-shot approval na ho.",
        )

    if not explicit_audio_consent and not one_shot_private_approval:
        return VoicePrivacyDecision(
            allowed=False,
            privacy_mode=privacy_mode,
            target_provider=provider_id,
            is_cloud_provider=True,
            code="AUDIO_UPLOAD_CONSENT_REQUIRED",
            reason="Text Cloud Chat enabled hone se audio upload auto-allow nahi hota. Explicit Speech Consent enable karein.",
        )

    return VoicePrivacyDecision(
        allowed=True,
        privacy_mode=privacy_mode,
        target_provider=provider_id,
        is_cloud_provider=True,
        code="CLOUD_AUDIO_APPROVED",
        reason="Explicit audio consent confirmed for this request (raw audio discarded immediately after use).",
    )
