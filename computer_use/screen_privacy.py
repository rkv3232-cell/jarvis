"""Privacy-first sensitive-target guard for screen capture & UI inspection (v1.0.0-rc3).

Non-negotiable rule:
- Blocks protected targets at the EARLIEST safe boundary using ONLY process name / window title
  metadata — NEVER captures or inspects window contents to decide eligibility!
- Hard-locks continuous screen capture OFF.
- Requires separate explicit consent + frame preview approval for cloud vision.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

# Protected target patterns (never capture, never enumerate child values, never upload!)
_PROTECTED_RE = re.compile(
    r"(?i)("
    r"aadhaar|aadhar|uidai|ucl|sansodhan|enrol+ment\s+client|"
    r"bank|netbanking|upi|paytm|phonepe|gpay|razorpay|checkout|card\s+payment|credit\s+card|"
    r"password|passcode|bitwarden|keepass|1password|lastpass|dashlane|keychain|"
    r"\botp\b|two[- ]factor|authenticator|verification\s+code|"
    r"provider_secrets|\.dpapi|credential|token\s+manager|private\s+key|"
    r"incognito|inprivate|wallet|metamask|trading\s+order|broker"
    r")"
)


@dataclass(frozen=True)
class ScreenPrivacyDecision:
    allowed: bool
    code: str
    reason: str
    continuous_capture_allowed: bool = False
    cloud_upload_allowed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "allowed": self.allowed,
            "code": self.code,
            "reason": self.reason,
            "continuous_capture_allowed": self.continuous_capture_allowed,
            "cloud_upload_allowed": self.cloud_upload_allowed,
        }


def is_protected_target(title: str = "", process_name: str = "") -> tuple[bool, str]:
    """Check window metadata ONLY (never reads contents) for protected/sensitive apps."""
    combined = f"{title or ''} {process_name or ''}"
    m = _PROTECTED_RE.search(combined)
    if m:
        return True, f"Protected target pattern matched ({m.group(1).lower()})"
    return False, ""


def evaluate_capture_target(
    *,
    window_title: str = "",
    process_name: str = "",
    explicit_window_selected: bool = False,
    one_shot_only: bool = True,
) -> ScreenPrivacyDecision:
    if not one_shot_only:
        return ScreenPrivacyDecision(
            allowed=False,
            code="CONTINUOUS_CAPTURE_LOCKED_OFF",
            reason="Continuous screen capture permanently disabled hai. Sirf one-shot capture allowed hai.",
        )
    if not explicit_window_selected:
        return ScreenPrivacyDecision(
            allowed=False,
            code="EXPLICIT_TARGET_REQUIRED",
            reason="Automatic full-desktop capture blocked hai. Ek approved window explicitly select karein.",
        )
    blocked, why = is_protected_target(window_title, process_name)
    if blocked:
        return ScreenPrivacyDecision(
            allowed=False,
            code="PROTECTED_TARGET_BLOCKED",
            reason=f"Safety lock: {why}. Screen capture aur UI inspection earliest boundary par block kar diya gaya.",
        )
    return ScreenPrivacyDecision(
        allowed=True,
        code="LOCAL_ONESHOT_ALLOWED",
        reason="One-shot local preview allowed (cloud upload OFF jab tak explicit consent + preview approval na ho).",
        continuous_capture_allowed=False,
        cloud_upload_allowed=False,
    )


def evaluate_cloud_vision_egress(
    *,
    window_title: str = "",
    process_name: str = "",
    explicit_vision_consent: bool = False,
    preview_approved: bool = False,
    verified_zero_cost_vision_provider: bool = False,
) -> ScreenPrivacyDecision:
    blocked, why = is_protected_target(window_title, process_name)
    if blocked:
        return ScreenPrivacyDecision(
            allowed=False,
            code="PROTECTED_TARGET_BLOCKED",
            reason=f"Cloud upload blocked: {why}.",
        )
    if not explicit_vision_consent:
        return ScreenPrivacyDecision(
            allowed=False,
            code="VISION_CONSENT_REQUIRED",
            reason="Cloud vision ke liye alag explicit consent zaroori hai (Cloud Chat permission kaafi nahi hai).",
        )
    if not preview_approved:
        return ScreenPrivacyDecision(
            allowed=False,
            code="FRAME_PREVIEW_APPROVAL_REQUIRED",
            reason="Exact captured frame ko upload se pehle user preview approval chahiye.",
        )
    if not verified_zero_cost_vision_provider:
        return ScreenPrivacyDecision(
            allowed=False,
            code="CLOUD_VISION_PROVIDER_BLOCKED",
            reason="Koi approved zero-cost vision provider configured/verified nahi hai.",
        )
    return ScreenPrivacyDecision(
        allowed=True,
        code="CLOUD_VISION_APPROVED",
        reason="Explicit vision consent, frame preview approval aur zero-cost provider verified.",
        cloud_upload_allowed=True,
    )
