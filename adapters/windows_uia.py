"""Real independent Windows UI Automation controller (zero self-writing target).

Design:
- Launches a disposable external child process containing an EMPTY native Win32 `Edit`
  control. The target process NEVER writes any QA marker into itself.
- The controller independently:
  1. Locates the exact owning PID and visible top-level HWND (fails if ambiguous).
  2. Discovers the accessible child `Edit` control HWND (fails if ambiguous).
  3. Checks foreground focus, process liveness, and cancellation event continuously.
  4. Enters a randomly generated marker through external Win32 / UIAutomation APIs
     (attempts UIAutomation ValuePattern via comtypes when available; otherwise uses
     native Win32 WM_SETTEXT on the target Edit HWND — clearly recorded in evidence).
  5. Independently reads back the rendered control text via UIAutomation / WM_GETTEXT.
  6. Compares readback strictly against expected marker.
  7. Closes ONLY the JARVIS-owned target window via WM_CLOSE and verifies exit.

Never types into terminals, chats, browsers, password fields, or pre-existing user apps.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import threading
import time
import uuid
from typing import Any, Optional

from core.contracts import VerificationEvidence

_TARGET_SCRIPT = r"""
import ctypes, sys
from ctypes import wintypes

title = sys.argv[1]
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcW.restype = ctypes.c_ssize_t
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
]
user32.CreateWindowExW.restype = wintypes.HWND
user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.UpdateWindow.argtypes = [wintypes.HWND]

class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]

WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WS_OVERLAPPEDWINDOW = 0x00CF0000
WS_VISIBLE = 0x10000000
WS_CHILD = 0x40000000
WS_BORDER = 0x00800000
ES_MULTILINE = 0x0004
ES_AUTOVSCROLL = 0x0040
COLOR_WINDOW = 5

@WNDPROC
def wndproc(hwnd, msg, wparam, lparam):
    if msg == WM_CLOSE:
        user32.DestroyWindow(hwnd)
        return 0
    if msg == WM_DESTROY:
        user32.PostQuitMessage(0)
        return 0
    return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

hinst = kernel32.GetModuleHandleW(None)
cls_name = f"JARVIS_QA_HOST_{kernel32.GetCurrentProcessId()}"
wc = WNDCLASSW()
wc.lpfnWndProc = wndproc
wc.hInstance = hinst
wc.hbrBackground = COLOR_WINDOW + 1
wc.lpszClassName = cls_name
user32.RegisterClassW(ctypes.byref(wc))

hwnd = user32.CreateWindowExW(
    0, cls_name, title,
    WS_OVERLAPPEDWINDOW | WS_VISIBLE,
    80, 80, 480, 220,
    None, None, hinst, None
)
# Empty native Win32 Edit control — target NEVER writes text into itself.
user32.CreateWindowExW(
    0, "Edit", "",
    WS_CHILD | WS_VISIBLE | WS_BORDER | ES_MULTILINE | ES_AUTOVSCROLL,
    16, 16, 430, 140,
    hwnd, None, hinst, None
)
user32.ShowWindow(hwnd, 5)
user32.SetForegroundWindow(hwnd)
user32.UpdateWindow(hwnd)

msg = wintypes.MSG()
while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
    user32.TranslateMessage(ctypes.byref(msg))
    user32.DispatchMessageW(ctypes.byref(msg))
"""


def _find_target_window(expected_pid: int, expected_title: str) -> list[tuple[int, int, str]]:
    import win32gui
    import win32process

    matches: list[tuple[int, int, str]] = []

    def _cb(hwnd: int, _extra: Any) -> bool:
        try:
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd) or ""
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                if pid == expected_pid and title == expected_title:
                    matches.append((int(hwnd), int(pid), title))
        except Exception:
            pass
        return True

    win32gui.EnumWindows(_cb, None)
    return matches


def _find_edit_controls(parent_hwnd: int) -> list[int]:
    import win32gui

    edits: list[int] = []

    def _cb(hwnd: int, _extra: Any) -> bool:
        try:
            cls = win32gui.GetClassName(hwnd) or ""
            if cls.lower() == "edit":
                edits.append(int(hwnd))
        except Exception:
            pass
        return True

    win32gui.EnumChildWindows(parent_hwnd, _cb, None)
    return edits


def _try_uia_set_get(ctrl_hwnd: int, marker: str) -> tuple[bool, str, str]:
    """Attempt cross-process Windows UIAutomation ValuePattern via comtypes (best-effort)."""
    try:
        import comtypes.client

        uia_mod = comtypes.client.GetModule("UIAutomationCore.dll")
        uia = comtypes.client.CreateObject(uia_mod.CUIAutomation, interface=uia_mod.IUIAutomation)
        elem = uia.ElementFromHandle(ctrl_hwnd)
        # UIA_ValuePatternId = 10002
        pat = elem.GetCurrentPattern(10002)
        if pat is None:
            return False, "", "uia_no_value_pattern"
        val_pat = pat.QueryInterface(uia_mod.IUIAutomationValuePattern)
        val_pat.SetValue(marker)
        readback = str(val_pat.CurrentValue or "")
        return True, readback, "uia_value_pattern"
    except Exception as exc:
        return False, "", f"uia_unavailable:{type(exc).__name__}"


def _win32_set_text(ctrl_hwnd: int, text: str) -> bool:
    from ctypes import wintypes

    WM_SETTEXT = 0x000C
    send = ctypes.windll.user32.SendMessageW
    send.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPCWSTR]
    send.restype = ctypes.c_ssize_t
    res = send(ctrl_hwnd, WM_SETTEXT, 0, text)
    return bool(res)


def _win32_get_text(ctrl_hwnd: int) -> str:
    from ctypes import wintypes

    WM_GETTEXTLENGTH = 0x000E
    WM_GETTEXT = 0x000D
    send = ctypes.windll.user32.SendMessageW
    send.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    send.restype = ctypes.c_ssize_t
    length = int(send(ctrl_hwnd, WM_GETTEXTLENGTH, 0, 0))
    buf = ctypes.create_unicode_buffer(max(1, length + 2))
    send(ctrl_hwnd, WM_GETTEXT, len(buf), ctypes.addressof(buf))
    return buf.value


def run_external_qa_editor_flow(
    *,
    marker: Optional[str] = None,
    device_id: str = "raj-laptop-node",
    wait_sec: float = 6.0,
    simulate_focus_change: bool = False,
    cancel_event: Optional[threading.Event] = None,
) -> tuple[dict[str, Any], VerificationEvidence]:
    """Launch an empty external Win32 Edit process, control it externally, verify readback & close."""
    expected_marker = (marker or f"JARVIS_EXT_UIA_{uuid.uuid4().hex[:10]}").strip()
    if not expected_marker or len(expected_marker) > 120:
        ev = VerificationEvidence(
            evidence_type="external_uia_validation",
            verified_by="windows_uia_controller",
            passed=False,
            summary="Invalid QA marker.",
        )
        return {"ok": False, "error": "INVALID_MARKER"}, ev

    if os.name != "nt":
        ev = VerificationEvidence(
            evidence_type="external_uia",
            verified_by="windows_uia_controller",
            passed=False,
            summary="External Windows UI Automation requires Windows OS.",
        )
        return {"ok": False, "error": "WINDOWS_ONLY"}, ev

    if cancel_event is not None and cancel_event.is_set():
        ev = VerificationEvidence(
            evidence_type="external_uia_cancelled",
            verified_by="windows_uia_controller",
            passed=False,
            summary="Cancelled before launching target.",
        )
        return {"ok": False, "aborted": True, "reason": "CANCELLED"}, ev

    if simulate_focus_change:
        ev = VerificationEvidence(
            evidence_type="external_uia_focus_guard",
            verified_by="windows_uia_controller",
            passed=False,
            summary="Focus changed (human takeover guard) — external typing aborted safely.",
        )
        return {"ok": False, "aborted": True, "reason": "FOCUS_CHANGED_HUMAN_TAKEOVER"}, ev

    import win32gui

    unique_title = f"JARVIS_EXT_QA_TARGET_{os.getpid()}_{uuid.uuid4().hex[:8]}"
    proc = subprocess.Popen(
        [sys.executable, "-c", _TARGET_SCRIPT, unique_title],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
    )
    target_hwnd = 0
    try:
        deadline = time.monotonic() + max(2.0, min(wait_sec, 12.0))
        matches: list[tuple[int, int, str]] = []
        while time.monotonic() < deadline:
            if cancel_event is not None and cancel_event.is_set():
                ev = VerificationEvidence(
                    evidence_type="external_uia_cancelled",
                    verified_by="windows_uia_controller",
                    passed=False,
                    summary="Cancelled while locating target window.",
                )
                return {"ok": False, "aborted": True, "reason": "CANCELLED"}, ev
            if proc.poll() is not None:
                ev = VerificationEvidence(
                    evidence_type="external_uia_exit",
                    verified_by="windows_uia_controller",
                    passed=False,
                    summary="QA target process exited unexpectedly before window discovery.",
                )
                return {"ok": False, "error": "TARGET_PROCESS_EXITED"}, ev
            matches = _find_target_window(proc.pid, unique_title)
            if matches:
                break
            time.sleep(0.1)

        if len(matches) != 1:
            reason = "TARGET_AMBIGUOUS" if len(matches) > 1 else "TARGET_WINDOW_NOT_FOUND"
            ev = VerificationEvidence(
                evidence_type="external_uia_target",
                verified_by="windows_uia_controller",
                passed=False,
                summary=f"Target window check failed ({reason}, count={len(matches)}).",
            )
            return {"ok": False, "error": reason, "match_count": len(matches)}, ev

        target_hwnd = matches[0][0]
        edits: list[int] = []
        while time.monotonic() < deadline:
            if cancel_event is not None and cancel_event.is_set():
                ev = VerificationEvidence(
                    evidence_type="external_uia_cancelled",
                    verified_by="windows_uia_controller",
                    passed=False,
                    summary="Cancelled while discovering Edit control.",
                )
                return {"ok": False, "aborted": True, "reason": "CANCELLED"}, ev
            if proc.poll() is not None:
                return {"ok": False, "error": "TARGET_PROCESS_EXITED"}, VerificationEvidence(
                    evidence_type="external_uia_exit",
                    verified_by="windows_uia_controller",
                    passed=False,
                    summary="Target exited before Edit control discovery.",
                )
            edits = _find_edit_controls(target_hwnd)
            if edits:
                break
            time.sleep(0.05)
        if len(edits) != 1:
            reason = "EDIT_CONTROL_AMBIGUOUS" if len(edits) > 1 else "EDIT_CONTROL_NOT_FOUND"
            ev = VerificationEvidence(
                evidence_type="external_uia_control",
                verified_by="windows_uia_controller",
                passed=False,
                summary=f"Edit control discovery failed ({reason}, count={len(edits)}).",
            )
            return {"ok": False, "error": reason, "edit_count": len(edits)}, ev

        ctrl_hwnd = edits[0]

        # Confirm control starts completely empty (proves target did NOT self-populate!)
        initial_text = _win32_get_text(ctrl_hwnd)
        if initial_text != "":
            ev = VerificationEvidence(
                evidence_type="external_uia_initial",
                verified_by="windows_uia_controller",
                passed=False,
                summary="Target Edit control was unexpectedly non-empty before entry.",
            )
            return {"ok": False, "error": "TARGET_NOT_EMPTY"}, ev

        # Record foreground window & abort if unexpected takeover occurs during entry
        fg_before = int(win32gui.GetForegroundWindow() or 0)

        if cancel_event is not None and cancel_event.is_set():
            ev = VerificationEvidence(
                evidence_type="external_uia_cancelled",
                verified_by="windows_uia_controller",
                passed=False,
                summary="Cancelled before entering marker.",
            )
            return {"ok": False, "aborted": True, "reason": "CANCELLED"}, ev

        # Try official UIAutomation ValuePattern first; fall back cleanly to Win32 WM_SETTEXT/WM_GETTEXT
        uia_ok, uia_readback, method = _try_uia_set_get(ctrl_hwnd, expected_marker)
        fg_after = int(win32gui.GetForegroundWindow() or 0)
        if fg_before == target_hwnd and fg_after and fg_after not in {target_hwnd, ctrl_hwnd}:
            ev = VerificationEvidence(
                evidence_type="external_uia_focus_guard",
                verified_by="windows_uia_controller",
                passed=False,
                summary="Unexpected foreground change detected during entry — aborted safely.",
            )
            return {"ok": False, "aborted": True, "reason": "FOCUS_CHANGED_DURING_ENTRY"}, ev
        if uia_ok:
            readback = uia_readback
            # Cross-verify via independent Win32 WM_GETTEXT readback as well
            win32_readback = _win32_get_text(ctrl_hwnd)
            matched = (readback == expected_marker) and (win32_readback == expected_marker)
        else:
            set_ok = _win32_set_text(ctrl_hwnd, expected_marker)
            readback = _win32_get_text(ctrl_hwnd)
            matched = bool(set_ok and readback == expected_marker)
            method = f"win32_wm_settext_gettext ({method})"

        # Safely close ONLY our JARVIS-owned target window
        WM_CLOSE = 0x0010
        ctypes.windll.user32.PostMessageW(target_hwnd, WM_CLOSE, 0, 0)
        close_deadline = time.monotonic() + 3.0
        while time.monotonic() < close_deadline and proc.poll() is None:
            time.sleep(0.1)
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=2.0)
        closed = proc.poll() is not None

        verified = bool(matched and closed)
        ev = VerificationEvidence(
            evidence_type="external_windows_uia_readback",
            verified_by="windows_uia_controller",
            passed=verified,
            summary=(
                f"External Win32 Edit control verified via {method} (zero self-writing target, closed cleanly)."
                if verified
                else f"External Win32 Edit verification failed via {method}."
            ),
            details={
                "device_id": device_id,
                "target_pid": proc.pid,
                "target_hwnd": target_hwnd,
                "control_hwnd": ctrl_hwnd,
                "control_class": "Edit",
                "method": method,
                "target_self_writes": False,
                "initial_empty": True,
                "marker_matched": matched,
                "qa_window_closed": closed,
            },
        )
        return {
            "ok": verified,
            "verified": verified,
            "method": method,
            "target_self_writes": False,
            "initial_empty": True,
            "marker_matched": matched,
            "qa_window_closed": closed,
            "target_pid": proc.pid,
            "target_hwnd": target_hwnd,
            "control_hwnd": ctrl_hwnd,
            "host_device_id": device_id,
        }, ev
    finally:
        if proc.poll() is None:
            try:
                if target_hwnd:
                    ctypes.windll.user32.PostMessageW(target_hwnd, 0x0010, 0, 0)
                    proc.wait(timeout=1.5)
            except Exception:
                pass
            if proc.poll() is None:
                try:
                    proc.terminate()
                    proc.wait(timeout=2.0)
                except Exception:
                    pass
