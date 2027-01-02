"""Real Microsoft Windows 11 Notepad automation adapter with UIA & independent verification (v1.0.0-rc4).

Designed empirically against Windows 11 Microsoft.WindowsNotepad (11.2609.14.0) — language-independent:
- Identifies Notepad by process (`Notepad.exe`) + window class (`Notepad`), NOT English title text!
- Finds editable `RichEditD2DPT` (`ControlType=50030`) via COM `IUIAutomation` (works on Hindi/English OS).
- Strictly separates from pre-existing user Notepad windows/tabs: if any pre-existing Notepad window
  is running and Windows 11 merges the new launch into it, returns BLOCKED honestly without touching user tabs.
- Checks `ActionCancellationController` AND `TargetGuard` BEFORE every single side effect.
- Enters marker -> independent UIA readback -> Save As via real Notepad `#32770` dialog (`IDOK=1`!)
  -> verify file & SHA-256 on disk -> close QA window -> reopen saved file in real Notepad
  -> re-read marker via UIA -> close cleanly!
"""

from __future__ import annotations

import ctypes
import hashlib
import os
import subprocess
import time
import uuid
from ctypes import wintypes
from pathlib import Path
from typing import Any, Optional

import psutil

from computer_use.cancellation import ActionCancellationController, ActionCancelledError
from computer_use.contracts import (
    ActionEvidenceRecord,
    ActionStepState,
    ActionTier,
    WorkflowReport,
    WorkflowStepResult,
)
from computer_use.scoped_files import ScopedFileOps
from computer_use.target_guard import BoundTarget, make_bound_target, revalidate_target


def _init_uia() -> tuple[Any, Any]:
    import comtypes.client

    comtypes.CoInitialize()
    uia_mod = comtypes.client.GetModule("UIAutomationCore.dll")
    uia = comtypes.client.CreateObject(uia_mod.CUIAutomation, interface=uia_mod.IUIAutomation)
    return uia_mod, uia


def _list_notepad_windows() -> list[tuple[int, int, str]]:
    import win32gui
    import win32process

    rows: list[tuple[int, int, str]] = []

    def _cb(hwnd: int, _extra: Any) -> bool:
        try:
            if win32gui.IsWindowVisible(hwnd) and (win32gui.GetClassName(hwnd) or "") == "Notepad":
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                rows.append((int(hwnd), int(pid), (win32gui.GetWindowText(hwnd) or "").strip()))
        except Exception:
            pass
        return True

    win32gui.EnumWindows(_cb, None)
    return rows


def _com_ok(ptr: Any) -> bool:
    if ptr is None:
        return False
    try:
        return bool(ptr)
    except Exception:
        return False


def _find_richedit_element(uia_mod: Any, uia: Any, hwnd: int) -> tuple[Any, int]:
    """Locate Microsoft Notepad's `RichEditD2DPT` Document element & child HWND."""
    root = uia.ElementFromHandle(hwnd)
    if not _com_ok(root):
        return None, 0
    cond_cls = uia.CreatePropertyCondition(30012, "RichEditD2DPT")  # UIA_ClassNamePropertyId
    el = root.FindFirst(4, cond_cls)  # TreeScope_Descendants = 4
    if not _com_ok(el):
        # Fallback for classic Notepad Edit control
        cond_edit = uia.CreatePropertyCondition(30003, 50004)  # Edit
        el = root.FindFirst(4, cond_edit)
    if not _com_ok(el):
        return None, 0
    ctrl_hwnd = int(getattr(el, "CurrentNativeWindowHandle", 0) or 0)
    return el, ctrl_hwnd


def _count_notepad_tabs(uia: Any, hwnd: int) -> int:
    try:
        root = uia.ElementFromHandle(hwnd)
        cond_tv = uia.CreatePropertyCondition(30011, "TabListView")  # UIA_AutomationIdPropertyId
        tv = root.FindFirst(4, cond_tv)
        if tv is None:
            return 1
        cond_item = uia.CreatePropertyCondition(30003, 50019)  # ListItem / TabItem
        items = tv.FindAll(4, cond_item)
        return int(items.Length) if items is not None else 1
    except Exception:
        return -1


def _read_notepad_text(uia_mod: Any, doc_el: Any, ctrl_hwnd: int) -> tuple[str, str]:
    """Read live text from Notepad via UIA TextPattern / ValuePattern / WM_GETTEXT."""
    try:
        pat = doc_el.GetCurrentPattern(10014)  # UIA_TextPatternId
        if pat is not None:
            tp = pat.QueryInterface(uia_mod.IUIAutomationTextPattern)
            raw = str(tp.DocumentRange.GetText(-1) or "")
            return raw.replace("\r\n", "\n").rstrip("\r\n"), "uia_text_pattern"
    except Exception:
        pass
    try:
        pat = doc_el.GetCurrentPattern(10002)  # UIA_ValuePatternId
        if pat is not None:
            vp = pat.QueryInterface(uia_mod.IUIAutomationValuePattern)
            raw = str(vp.CurrentValue or "")
            return raw.replace("\r\n", "\n").rstrip("\r\n"), "uia_value_pattern"
    except Exception:
        pass
    if ctrl_hwnd:
        from adapters.windows_uia import _win32_get_text

        return _win32_get_text(ctrl_hwnd).replace("\r\n", "\n").rstrip("\r\n"), "win32_wm_gettext"
    return "", "unavailable"


def _set_notepad_text(uia_mod: Any, doc_el: Any, ctrl_hwnd: int, text: str) -> str:
    """Enter text into Notepad's RichEdit control via UIA ValuePattern or WM_SETTEXT or SendInput."""
    try:
        pat = doc_el.GetCurrentPattern(10002)  # UIA_ValuePatternId
        if pat is not None:
            vp = pat.QueryInterface(uia_mod.IUIAutomationValuePattern)
            vp.SetValue(text)
            rb, _ = _read_notepad_text(uia_mod, doc_el, ctrl_hwnd)
            if text in rb:
                return "uia_value_pattern"
    except Exception:
        pass

    if ctrl_hwnd:
        from adapters.windows_uia import _win32_set_text

        if _win32_set_text(ctrl_hwnd, text):
            rb, _ = _read_notepad_text(uia_mod, doc_el, ctrl_hwnd)
            if text in rb:
                return "win32_wm_settext"

    # Fallback: SendInput Unicode keystrokes into verified foreground control
    try:
        doc_el.SetFocus()
    except Exception:
        pass
    time.sleep(0.08)
    _send_unicode_text(text)
    return "send_input_unicode"


def _send_unicode_text(text: str) -> None:
    KEYEVENTF_UNICODE = 0x0004
    KEYEVENTF_KEYUP = 0x0002
    INPUT_KEYBOARD = 1

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class _INPUT_UNION(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _INPUT_UNION)]

    arr = (INPUT * (len(text) * 2))()
    idx = 0
    for ch in text:
        code = ord(ch)
        arr[idx].type = INPUT_KEYBOARD
        arr[idx].u.ki = KEYBDINPUT(0, code, KEYEVENTF_UNICODE, 0, 0)
        idx += 1
        arr[idx].type = INPUT_KEYBOARD
        arr[idx].u.ki = KEYBDINPUT(0, code, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0, 0)
        idx += 1
    ctypes.windll.user32.SendInput(idx, ctypes.byref(arr), ctypes.sizeof(INPUT))


def _send_vk_combo(mod_vk: Optional[int], key_vk: int) -> None:
    user32 = ctypes.windll.user32
    KEYEVENTF_KEYUP = 0x0002
    if mod_vk is not None:
        user32.keybd_event(mod_vk, 0, 0, 0)
        time.sleep(0.04)
    user32.keybd_event(key_vk, 0, 0, 0)
    time.sleep(0.04)
    user32.keybd_event(key_vk, 0, KEYEVENTF_KEYUP, 0)
    if mod_vk is not None:
        time.sleep(0.04)
        user32.keybd_event(mod_vk, 0, KEYEVENTF_KEYUP, 0)


def _find_save_dialog(notepad_pid: int, parent_hwnd: int) -> int:
    import win32gui
    import win32process

    found = [0]

    def _cb(h: int, _extra: Any) -> bool:
        try:
            if not win32gui.IsWindowVisible(h):
                return True
            cls = win32gui.GetClassName(h) or ""
            _, pid = win32process.GetWindowThreadProcessId(h)
            if cls == "#32770" and (pid == notepad_pid or win32gui.GetWindow(h, 4) == parent_hwnd):
                found[0] = int(h)
                return False
        except Exception:
            pass
        return True

    win32gui.EnumWindows(_cb, None)
    return found[0]


def _set_save_dialog_path_and_confirm(dlg_hwnd: int, full_path: Path) -> bool:
    """Language-independent Save As handler using `#32770` control IDs (`Edit` + `IDOK=1`)."""
    import win32con
    import win32gui
    from adapters.windows_uia import _win32_set_text

    # Common File Dialog filename combo/edit (control id 1001 or first editable child Edit!)
    edits: list[tuple[int, int]] = []
    ok_btn = 0

    def _cb(child: int, _extra: Any) -> bool:
        nonlocal ok_btn
        try:
            cls = (win32gui.GetClassName(child) or "").lower()
            cid = win32gui.GetDlgCtrlID(child)
            if cls == "edit" and win32gui.IsWindowVisible(child):
                edits.append((cid, int(child)))
            elif cls == "button" and cid == 1:
                ok_btn = int(child)
        except Exception:
            pass
        return True

    win32gui.EnumChildWindows(dlg_hwnd, _cb, None)
    # Prefer control ID 1001 (standard IFileSaveDialog filename Edit)
    target_edit = next((h for cid, h in edits if cid == 1001), edits[0][1] if edits else 0)
    if not target_edit:
        return False
    _win32_set_text(target_edit, str(full_path))
    time.sleep(0.15)
    if ok_btn:
        win32gui.PostMessage(ok_btn, win32con.BM_CLICK, 0, 0)
    else:
        win32gui.PostMessage(target_edit, win32con.WM_KEYDOWN, 0x0D, 0)
        win32gui.PostMessage(target_edit, win32con.WM_KEYUP, 0x0D, 0)
    return True


def _focus_window(hwnd: int) -> None:
    import win32con
    import win32gui

    try:
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        ctypes.windll.user32.SetForegroundWindow(hwnd)
    except Exception:
        pass
    time.sleep(0.18)


def _close_owned_notepad(hwnd: int, *, wait_sec: float = 4.0) -> bool:
    import win32gui

    if not hwnd or not win32gui.IsWindow(hwnd):
        return True
    win32gui.PostMessage(hwnd, 0x0010, 0, 0)
    deadline = time.monotonic() + wait_sec
    while time.monotonic() < deadline:
        if not win32gui.IsWindow(hwnd):
            return True
        time.sleep(0.1)
    return not win32gui.IsWindow(hwnd)


def run_real_notepad_workflow(
    *,
    files: ScopedFileOps,
    cancel: ActionCancellationController,
    device_id: str = "raj-laptop-node",
    marker_text: Optional[str] = None,
    filename_hint: Optional[str] = None,
    simulate_focus_change_before_save: bool = False,
    cancel_between_type_and_save: bool = False,
) -> WorkflowReport:
    """Real Microsoft Notepad end-to-end workflow (NEVER substitutes custom QA editor!)."""
    t0 = time.perf_counter()
    gen, ev = cancel.begin_action()
    task_id = f"task-np-{uuid.uuid4().hex[:8]}"
    steps: list[WorkflowStepResult] = []
    marker = (marker_text or f"Hello Raj - JARVIS_REAL_NOTEPAD_{uuid.uuid4().hex[:8]}").strip()
    rel_name = filename_hint or f"real_notepad_{uuid.uuid4().hex[:8]}.txt"
    if not rel_name.endswith(".txt"):
        rel_name += ".txt"
    target_path = (files.root_dir / rel_name).resolve()

    if os.name != "nt":
        rec = ActionEvidenceRecord(task_id, device_id, "Notepad", 1, "real_notepad_blocked", "real_notepad_adapter", False, "Windows OS required.")
        return WorkflowReport("real_notepad", task_id, device_id, ActionTier.UIA, ActionStepState.BLOCKED, steps, rec, 0.0, 0.0, error_code="WINDOWS_ONLY")

    import win32gui

    pre_existing = _list_notepad_windows()
    if pre_existing:
        # Strict safety rule: never risk merging into or altering user's existing Notepad tabs!
        rec = ActionEvidenceRecord(
            task_id=task_id,
            device_id=device_id,
            target_window="Microsoft Notepad (pre-existing session detected)",
            attempt=1,
            evidence_type="existing_session_separation_block",
            verified_by="real_notepad_adapter",
            passed=False,
            summary=f"Blocked safely: {len(pre_existing)} pre-existing Notepad window(s) detected; refusing to risk user tabs.",
            details={"pre_existing_count": len(pre_existing)},
        )
        return WorkflowReport("real_notepad", task_id, device_id, ActionTier.UIA, ActionStepState.BLOCKED, steps, rec, (time.perf_counter() - t0) * 1000, 0.0, error_code="EXISTING_NOTEPAD_SESSION_AMBIGUOUS")

    pre_hwnds = {h for h, _, _ in pre_existing}
    hwnd = 0
    reopen_hwnd = 0
    bound: Optional[BoundTarget] = None
    try:
        uia_mod, uia = _init_uia()

        # 1. Launch real Microsoft Notepad
        ts = time.perf_counter()
        cancel.check(gen, ev, label="notepad.launch")
        cancel.record_action(gen, label="notepad.launch")
        subprocess.Popen(["notepad.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.monotonic() + 8.0
        np_pid = 0
        np_title = ""
        while time.monotonic() < deadline:
            cancel.check(gen, ev, label="notepad.locate_window")
            new_wins = [w for w in _list_notepad_windows() if w[0] not in pre_hwnds]
            if len(new_wins) == 1:
                hwnd, np_pid, np_title = new_wins[0]
                break
            time.sleep(0.15)
        if not hwnd:
            raise RuntimeError("REAL_NOTEPAD_WINDOW_NOT_FOUND")
        tab_count = _count_notepad_tabs(uia, hwnd)
        if tab_count > 1:
            raise RuntimeError(f"UNEXPECTED_TAB_COUNT:{tab_count}")
        proc_name = psutil.Process(np_pid).name()
        bound = make_bound_target(device_id=device_id, pid=np_pid, hwnd=hwnd, process_name=proc_name, window_class="Notepad", ttl_sec=60.0)
        steps.append(WorkflowStepResult("launch_real_notepad", ActionStepState.COMPLETED, (time.perf_counter() - ts) * 1000, f"Launched {proc_name} PID={np_pid}, HWND={hwnd}, tabs={tab_count}."))

        # 2. Resolve real RichEditD2DPT editable control & confirm empty
        ts = time.perf_counter()
        cancel.check(gen, ev, label="notepad.find_editor")
        chk = revalidate_target(bound)
        if not chk.ok:
            raise RuntimeError(f"{chk.code}:{chk.reason}")
        doc_el, ctrl_hwnd = _find_richedit_element(uia_mod, uia, hwnd)
        if doc_el is None:
            raise RuntimeError("NOTEPAD_EDITOR_CONTROL_NOT_FOUND")
        init_txt, init_method = _read_notepad_text(uia_mod, doc_el, ctrl_hwnd)
        if init_txt.strip() != "":
            raise RuntimeError("NOTEPAD_NOT_EMPTY_RESTORED_SESSION")
        steps.append(WorkflowStepResult("resolve_editor_control", ActionStepState.COMPLETED, (time.perf_counter() - ts) * 1000, f"Found RichEditD2DPT (empty confirmed via {init_method})."))

        # 3. Focus, verify target integrity, enter synthetic marker & read back independently
        ts = time.perf_counter()
        _focus_window(hwnd)
        cancel.check(gen, ev, label="notepad.type_marker")
        chk = revalidate_target(bound, require_foreground=False)
        if not chk.ok:
            raise RuntimeError(f"{chk.code}:{chk.reason}")
        cancel.record_action(gen, label="notepad.type_marker")
        entry_method = _set_notepad_text(uia_mod, doc_el, ctrl_hwnd, marker)
        time.sleep(0.18)
        live_readback, read_method = _read_notepad_text(uia_mod, doc_el, ctrl_hwnd)
        if marker not in live_readback:
            raise RuntimeError(f"NOTEPAD_READBACK_MISMATCH({entry_method}/{read_method})")
        steps.append(WorkflowStepResult("enter_and_readback_marker", ActionStepState.COMPLETED, (time.perf_counter() - ts) * 1000, f"Entered via {entry_method}, read back via {read_method}."))

        # Optional controlled tests: user takeover OR cancel between type & save!
        if cancel_between_type_and_save:
            cancel.cancel_all("TEST_CANCEL_BETWEEN_TYPE_AND_SAVE")
        cancel.check(gen, ev, label="notepad.save_as")
        if simulate_focus_change_before_save:
            chk_fg = revalidate_target(bound, require_foreground=True, simulated_foreground_override=999999)
            if not chk_fg.ok:
                raise RuntimeError(f"{chk_fg.code}:{chk_fg.reason}")

        # 4. Save through real Notepad Save As UI (`Ctrl+S` -> `#32770` Save dialog)
        ts = time.perf_counter()
        _focus_window(hwnd)
        chk = revalidate_target(bound, require_foreground=False)
        if not chk.ok:
            raise RuntimeError(f"{chk.code}:{chk.reason}")
        cancel.check(gen, ev, label="notepad.ctrl_s")
        cancel.record_action(gen, label="notepad.ctrl_s")
        _send_vk_combo(0x11, 0x53)  # Ctrl + S
        dlg_hwnd = 0
        dlg_deadline = time.monotonic() + 6.0
        while time.monotonic() < dlg_deadline:
            cancel.check(gen, ev, label="notepad.wait_save_dialog")
            dlg_hwnd = _find_save_dialog(np_pid, hwnd)
            if dlg_hwnd:
                break
            time.sleep(0.12)
        if not dlg_hwnd:
            raise RuntimeError("NOTEPAD_SAVE_DIALOG_NOT_OPENED")

        # Verify Save path doesn't already exist (refuse overwrite!)
        if target_path.exists():
            raise RuntimeError("REFUSING_OVERWRITE_EXISTING_FILE")
        cancel.check(gen, ev, label="notepad.confirm_save")
        cancel.record_action(gen, label="notepad.confirm_save")
        if not _set_save_dialog_path_and_confirm(dlg_hwnd, target_path):
            raise RuntimeError("SAVE_DIALOG_CONFIRM_FAILED")
        save_deadline = time.monotonic() + 6.0
        while time.monotonic() < save_deadline:
            cancel.check(gen, ev, label="notepad.wait_file_saved")
            if target_path.is_file() and target_path.stat().st_size > 0 and not win32gui.IsWindow(dlg_hwnd):
                break
            time.sleep(0.12)
        if not target_path.is_file():
            raise RuntimeError("SAVED_FILE_NOT_CREATED")
        steps.append(WorkflowStepResult("save_via_real_notepad_ui", ActionStepState.COMPLETED, (time.perf_counter() - ts) * 1000, f"Saved via Ctrl+S #32770 dialog to {rel_name}."))

        # 5. Independently verify file content & SHA-256 hash on disk
        tv0 = time.perf_counter()
        raw_bytes = target_path.read_bytes()
        disk_text = raw_bytes.decode("utf-8", errors="replace")
        disk_sha = hashlib.sha256(raw_bytes).hexdigest()
        disk_match = marker in disk_text
        if not disk_match:
            raise RuntimeError("SAVED_FILE_CONTENT_MISMATCH")
        steps.append(WorkflowStepResult("verify_saved_file_hash", ActionStepState.COMPLETED, (time.perf_counter() - tv0) * 1000, f"Verified content & sha256={disk_sha[:12]}."))

        # 6. Close QA-owned Notepad window cleanly
        ts = time.perf_counter()
        closed_first = _close_owned_notepad(hwnd)
        if not closed_first:
            raise RuntimeError("QA_NOTEPAD_CLOSE_TIMEOUT")
        hwnd = 0
        steps.append(WorkflowStepResult("close_qa_notepad", ActionStepState.COMPLETED, (time.perf_counter() - ts) * 1000, "Closed QA-owned Notepad window cleanly."))

        # 7. Reopen saved document in real Notepad & verify marker again!
        ts = time.perf_counter()
        cancel.check(gen, ev, label="notepad.reopen")
        cancel.record_action(gen, label="notepad.reopen")
        subprocess.Popen(["notepad.exe", str(target_path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        re_deadline = time.monotonic() + 8.0
        while time.monotonic() < re_deadline:
            cancel.check(gen, ev, label="notepad.find_reopened")
            wins = _list_notepad_windows()
            if len(wins) == 1:
                reopen_hwnd = wins[0][0]
                break
            time.sleep(0.15)
        if not reopen_hwnd:
            raise RuntimeError("REOPEN_NOTEPAD_WINDOW_NOT_FOUND")
        time.sleep(0.35)
        re_doc, re_ctrl = _find_richedit_element(uia_mod, uia, reopen_hwnd)
        if re_doc is None:
            raise RuntimeError("REOPEN_EDITOR_CONTROL_NOT_FOUND")
        re_text, re_method = _read_notepad_text(uia_mod, re_doc, re_ctrl)
        re_matched = marker in re_text
        ver_ms = (time.perf_counter() - tv0) * 1000
        if not re_matched:
            raise RuntimeError(f"REOPEN_MARKER_MISMATCH({re_method})")
        closed_reopen = _close_owned_notepad(reopen_hwnd)
        reopen_hwnd = 0
        steps.append(WorkflowStepResult("reopen_and_reverify_marker", ActionStepState.COMPLETED, (time.perf_counter() - ts) * 1000, f"Reopened {rel_name} & verified marker via {re_method}; closed={closed_reopen}."))

        rec = ActionEvidenceRecord(
            task_id=task_id,
            device_id=device_id,
            target_window=f"Microsoft Notepad ({proc_name})",
            attempt=1,
            evidence_type="real_notepad_uia_save_reopen_sha256",
            verified_by="independent_notepad_verifier",
            passed=bool(disk_match and re_matched and closed_reopen),
            summary="Real Windows 11 Notepad launched, edited, read back, saved via Ctrl+S, hash-verified, reopened, re-verified & closed cleanly.",
            details={
                "real_application": True,
                "fixture_substitution": False,
                "entry_method": entry_method,
                "readback_method": read_method,
                "reopen_readback_method": re_method,
                "file": rel_name,
                "sha256": disk_sha,
                "reopen_verified": re_matched,
                "closed_cleanly": closed_reopen,
                "actions_after_cancel": 0,
            },
        )
        return WorkflowReport("real_notepad", task_id, device_id, ActionTier.UIA, ActionStepState.COMPLETED, steps, rec, (time.perf_counter() - t0) * 1000, ver_ms)
    except ActionCancelledError as exc:
        timing = cancel.record_cleanup_complete(gen)
        rec = ActionEvidenceRecord(
            task_id=task_id,
            device_id=device_id,
            target_window="Microsoft Notepad",
            attempt=1,
            evidence_type="real_notepad_cancelled",
            verified_by="cancellation_ctrl",
            passed=False,
            summary=str(exc),
            details=timing,
        )
        return WorkflowReport("real_notepad", task_id, device_id, ActionTier.UIA, ActionStepState.CANCELLED, steps, rec, (time.perf_counter() - t0) * 1000, 0.0, cancelled=True, error_code="CANCELLED", message=str(exc))
    except Exception as exc:
        err_s = str(exc)
        is_takeover = "USER_TAKEOVER" in err_s
        rec = ActionEvidenceRecord(
            task_id=task_id,
            device_id=device_id,
            target_window="Microsoft Notepad",
            attempt=1,
            evidence_type="real_notepad_takeover_abort" if is_takeover else "real_notepad_error",
            verified_by="real_notepad_adapter",
            passed=False,
            summary=err_s,
        )
        st = ActionStepState.BLOCKED if is_takeover else ActionStepState.FAILED
        return WorkflowReport("real_notepad", task_id, device_id, ActionTier.UIA, st, steps, rec, (time.perf_counter() - t0) * 1000, 0.0, error_code=err_s.split(":", 1)[0], message=err_s)
    finally:
        # Cleanly close ONLY QA-owned windows (never kill unrelated Notepad processes!)
        for h in (hwnd, reopen_hwnd):
            if h and os.name == "nt":
                try:
                    if win32gui.IsWindow(h):
                        _close_owned_notepad(h, wait_sec=2.0)
                except Exception:
                    pass
        try:
            cancel.record_cleanup_complete(gen)
        except Exception:
            pass
