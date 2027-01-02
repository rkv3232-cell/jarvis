"""Target identity binding & human-takeover guard for Windows actions (v1.0.0-rc4).

Design guarantees:
- Revalidates device, PID, process name, HWND, class name, authorization TTL,
  sensitive-surface metadata, and optional foreground window ownership BEFORE every side effect.
- Zero global keylogging, zero continuous input hooks, zero long-term user activity tracking.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any, Optional

import psutil

from computer_use.screen_privacy import is_protected_target


@dataclass(frozen=True)
class BoundTarget:
    device_id: str
    expected_device_id: str
    pid: int
    hwnd: int
    process_name: str
    window_class: str
    authorized_until_mono: float
    control_hwnd: Optional[int] = None
    expected_title_substr: str = ""
    owner_tag: str = "qa_owned"


@dataclass(frozen=True)
class TargetCheckResult:
    ok: bool
    code: str
    reason: str
    foreground_hwnd: int = 0
    foreground_pid: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "code": self.code,
            "reason": self.reason,
            "foreground_hwnd": self.foreground_hwnd,
            "foreground_pid": self.foreground_pid,
        }


def make_bound_target(
    *,
    device_id: str,
    pid: int,
    hwnd: int,
    process_name: str,
    window_class: str = "",
    ttl_sec: float = 45.0,
    control_hwnd: Optional[int] = None,
    expected_title_substr: str = "",
) -> BoundTarget:
    return BoundTarget(
        device_id=device_id,
        expected_device_id=device_id,
        pid=int(pid),
        hwnd=int(hwnd),
        process_name=str(process_name or "").lower(),
        window_class=str(window_class or ""),
        authorized_until_mono=time.monotonic() + max(1.0, float(ttl_sec)),
        control_hwnd=control_hwnd,
        expected_title_substr=expected_title_substr,
    )


def revalidate_target(
    bound: BoundTarget,
    *,
    require_foreground: bool = False,
    allowed_extra_hwnds: tuple[int, ...] = (),
    simulated_foreground_override: Optional[int] = None,
) -> TargetCheckResult:
    """Revalidate exact target identity right before a side effect (never logs keystrokes)."""
    if bound.device_id != bound.expected_device_id:
        return TargetCheckResult(False, "DEVICE_BINDING_MISMATCH", "Target device binding mismatch.")
    if time.monotonic() > bound.authorized_until_mono:
        return TargetCheckResult(False, "AUTHORIZATION_EXPIRED", "Target action authorization TTL expired.")
    if not psutil.pid_exists(bound.pid):
        return TargetCheckResult(False, "TARGET_PROCESS_EXITED", f"Target PID {bound.pid} exited.")
    try:
        actual_proc = psutil.Process(bound.pid).name().lower()
    except Exception:
        return TargetCheckResult(False, "TARGET_PROCESS_EXITED", f"Target PID {bound.pid} unavailable.")
    if bound.process_name and actual_proc != bound.process_name.lower():
        return TargetCheckResult(
            False,
            "PROCESS_IDENTITY_CHANGED",
            f"Expected process '{bound.process_name}', got '{actual_proc}'.",
        )

    if os.name != "nt":
        return TargetCheckResult(False, "WINDOWS_ONLY", "Win32 target revalidation requires Windows.")

    import win32gui
    import win32process

    if not win32gui.IsWindow(bound.hwnd):
        return TargetCheckResult(False, "TARGET_WINDOW_CLOSED", f"HWND {bound.hwnd} no longer exists.")
    title = (win32gui.GetWindowText(bound.hwnd) or "").strip()
    blocked, why = is_protected_target(title, actual_proc)
    if blocked:
        return TargetCheckResult(False, "PROTECTED_TARGET_BLOCKED", f"Sensitive surface detected: {why}.")

    if bound.window_class:
        actual_cls = win32gui.GetClassName(bound.hwnd) or ""
        if actual_cls != bound.window_class:
            return TargetCheckResult(
                False,
                "WINDOW_CLASS_CHANGED",
                f"Expected class '{bound.window_class}', got '{actual_cls}'.",
            )

    if bound.expected_title_substr and bound.expected_title_substr.lower() not in title.lower():
        return TargetCheckResult(False, "WINDOW_TITLE_MISMATCH", "Window title changed unexpectedly.")

    if bound.control_hwnd is not None and not win32gui.IsWindow(bound.control_hwnd):
        return TargetCheckResult(False, "TARGET_CONTROL_MISSING", f"Control HWND {bound.control_hwnd} missing.")

    fg_hwnd = int(simulated_foreground_override) if simulated_foreground_override is not None else int(win32gui.GetForegroundWindow() or 0)
    fg_pid = 0
    if fg_hwnd:
        try:
            _, fg_pid = win32process.GetWindowThreadProcessId(fg_hwnd)
        except Exception:
            fg_pid = 0

    if require_foreground:
        allowed_hwnds = {bound.hwnd, *(bound.control_hwnd and (bound.control_hwnd,) or ()), *allowed_extra_hwnds}
        if simulated_foreground_override is not None:
            if fg_hwnd not in allowed_hwnds:
                return TargetCheckResult(
                    False,
                    "USER_TAKEOVER_FOCUS_CHANGED",
                    f"Active foreground changed to unexpected HWND {fg_hwnd} (human takeover guard).",
                    foreground_hwnd=fg_hwnd,
                    foreground_pid=fg_pid,
                )
        elif fg_hwnd not in allowed_hwnds and fg_pid != bound.pid:
            return TargetCheckResult(
                False,
                "USER_TAKEOVER_FOCUS_CHANGED",
                f"Unexpected foreground window (HWND {fg_hwnd}, PID {fg_pid}); aborting safely.",
                foreground_hwnd=fg_hwnd,
                foreground_pid=fg_pid,
            )

    return TargetCheckResult(True, "TARGET_VERIFIED", "Device, process, window & privacy guard verified.", foreground_hwnd=fg_hwnd, foreground_pid=fg_pid)
