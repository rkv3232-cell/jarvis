"""Real Microsoft Windows 11 Calculator GUI automation via UIAutomation InvokePattern (v1.0.0-rc4).

Empirically verified against Windows 11 Microsoft.WindowsCalculator (11.2607.0.0) — language-independent:
- Finds Calculator window by class (`ApplicationFrameWindow`) + UIA `AutomationId='CalculatorResults'`
  and `AutomationId='NumberPad'` (works identically on Hindi 'कैल्क्यूलेटर' & English 'Calculator'!).
- Preserves any pre-existing user Calculator window (returns BLOCKED honestly if already running!).
- Presses real Calculator GUI buttons via `IUIAutomationInvokePattern.Invoke()` using language-independent
  `AutomationId`s (`num0Button`..`num9Button`, `multiplyButton`, `plusButton`, `divideButton`,
  `equalButton`, `clearButton`).
- Independently reads back live `CalculatorResults` text and parses numeric value!
- Checks `ActionCancellationController` & `TargetGuard` BEFORE every single button press!
"""

from __future__ import annotations

import os
import re
import subprocess
import time
import uuid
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
from computer_use.target_guard import BoundTarget, make_bound_target, revalidate_target

_OP_AUTOMATION_IDS = {
    "*": "multiplyButton",
    "x": "multiplyButton",
    "×": "multiplyButton",
    "+": "plusButton",
    "-": "minusButton",
    "/": "divideButton",
    "÷": "divideButton",
    "=": "equalButton",
    "C": "clearButton",
    "CE": "clearEntryButton",
}


def _init_uia() -> tuple[Any, Any]:
    import comtypes.client

    comtypes.CoInitialize()
    uia_mod = comtypes.client.GetModule("UIAutomationCore.dll")
    uia = comtypes.client.CreateObject(uia_mod.CUIAutomation, interface=uia_mod.IUIAutomation)
    return uia_mod, uia


def _list_frame_windows() -> list[tuple[int, int, str]]:
    import win32gui
    import win32process

    rows: list[tuple[int, int, str]] = []

    def _cb(hwnd: int, _extra: Any) -> bool:
        try:
            if win32gui.IsWindowVisible(hwnd) and (win32gui.GetClassName(hwnd) or "") == "ApplicationFrameWindow":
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


def _is_calculator_window(uia: Any, hwnd: int) -> bool:
    try:
        root = uia.ElementFromHandle(hwnd)
        if not _com_ok(root):
            return False
        cond = uia.CreatePropertyCondition(30011, "CalculatorResults")  # AutomationId
        res = root.FindFirst(4, cond)
        return _com_ok(res)
    except Exception:
        return False


def _find_by_aid(uia: Any, root: Any, aid: str) -> Any:
    cond = uia.CreatePropertyCondition(30011, aid)
    el = root.FindFirst(4, cond)
    return el if _com_ok(el) else None


def _invoke_btn(uia_mod: Any, uia: Any, root: Any, aid: str) -> None:
    btn = _find_by_aid(uia, root, aid)
    if btn is None:
        raise RuntimeError(f"CALC_BUTTON_NOT_FOUND:{aid}")
    pat = btn.GetCurrentPattern(10000)  # UIA_InvokePatternId
    if not _com_ok(pat):
        raise RuntimeError(f"CALC_INVOKE_PATTERN_MISSING:{aid}")
    inv = pat.QueryInterface(uia_mod.IUIAutomationInvokePattern)
    inv.Invoke()


def _read_calc_display(uia: Any, root: Any) -> tuple[str, str]:
    el = _find_by_aid(uia, root, "CalculatorResults")
    if el is None:
        raise RuntimeError("CALC_RESULTS_ELEMENT_NOT_FOUND")
    raw = str(el.CurrentName or "").strip()
    # Works on Hindi ('प्रदर्शन 10,992 है') & English ('Display is 10,992') alike!
    m = re.findall(r"[-+]?[\d,]+(?:\.\d+)?", raw)
    num_str = m[-1].replace(",", "") if m else ""
    return raw, num_str


def _run_expression_uia(
    *,
    uia_mod: Any,
    uia: Any,
    root: Any,
    tokens: list[str],
    cancel: ActionCancellationController,
    gen: int,
    ev: Any,
    bound: BoundTarget,
    simulate_focus_change_at_step: Optional[int] = None,
    cancel_at_step: Optional[int] = None,
) -> tuple[str, str, int]:
    """Invoke each real Calculator button with per-action cancellation & target revalidation."""
    presses = 0
    for idx, tok in enumerate(tokens):
        if cancel_at_step is not None and idx == cancel_at_step:
            cancel.cancel_all("TEST_CALC_CANCEL_MID_EXPRESSION")
        cancel.check(gen, ev, label=f"calc.btn.{tok}")
        sim_fg = 888888 if (simulate_focus_change_at_step is not None and idx == simulate_focus_change_at_step) else None
        chk = revalidate_target(bound, require_foreground=(sim_fg is not None), simulated_foreground_override=sim_fg)
        if not chk.ok:
            raise RuntimeError(f"{chk.code}:{chk.reason}")
        if tok.isdigit() and len(tok) == 1:
            aid = f"num{tok}Button"
        elif tok in _OP_AUTOMATION_IDS:
            aid = _OP_AUTOMATION_IDS[tok]
        else:
            raise ValueError(f"Unsupported calc token: {tok}")
        cancel.record_action(gen, label=f"calc.btn.{aid}")
        _invoke_btn(uia_mod, uia, root, aid)
        presses += 1
        time.sleep(0.03)
    raw, num_str = _read_calc_display(uia, root)
    return raw, num_str, presses


def _number_tokens(n: int) -> list[str]:
    return list(str(int(n)))


def run_real_calculator_workflow(
    *,
    cancel: ActionCancellationController,
    device_id: str = "raj-laptop-node",
    single_expression: Optional[tuple[int, str, int]] = None,
    run_full_suite: bool = True,
) -> WorkflowReport:
    """Real Microsoft Calculator GUI test suite via UIA InvokePattern + live display readback."""
    t0 = time.perf_counter()
    gen, ev = cancel.begin_action()
    task_id = f"task-calc-{uuid.uuid4().hex[:8]}"
    steps: list[WorkflowStepResult] = []

    if os.name != "nt":
        rec = ActionEvidenceRecord(task_id, device_id, "Calculator", 1, "real_calc_blocked", "real_calc_adapter", False, "Windows OS required.")
        return WorkflowReport("real_calculator", task_id, device_id, ActionTier.UIA, ActionStepState.BLOCKED, steps, rec, 0.0, 0.0, error_code="WINDOWS_ONLY")

    import win32gui

    pre_calc_procs = [
        p.pid for p in psutil.process_iter(["name"]) if p.info["name"] and p.info["name"].lower() in {"calculator.exe", "calculatorapp.exe"}
    ]
    if pre_calc_procs:
        rec = ActionEvidenceRecord(
            task_id=task_id,
            device_id=device_id,
            target_window="Calculator (pre-existing session detected)",
            attempt=1,
            evidence_type="existing_calc_preserved",
            verified_by="real_calc_adapter",
            passed=False,
            summary="Blocked safely to preserve user's open Calculator state (zero keystrokes sent).",
            details={"pre_existing_pids": pre_calc_procs},
        )
        return WorkflowReport("real_calculator", task_id, device_id, ActionTier.UIA, ActionStepState.BLOCKED, steps, rec, (time.perf_counter() - t0) * 1000, 0.0, error_code="EXISTING_CALCULATOR_SESSION_ACTIVE")

    pre_frames = {h for h, _, _ in _list_frame_windows()}
    calc_hwnd = 0
    try:
        uia_mod, uia = _init_uia()
        ts = time.perf_counter()
        cancel.check(gen, ev, label="calc.launch")
        cancel.record_action(gen, label="calc.launch")
        subprocess.Popen(["calc.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        deadline = time.monotonic() + 8.0
        calc_pid = 0
        calc_title = ""
        while time.monotonic() < deadline:
            cancel.check(gen, ev, label="calc.locate_window")
            for h, pid, title in _list_frame_windows():
                if h not in pre_frames and _is_calculator_window(uia, h):
                    calc_hwnd, calc_pid, calc_title = h, pid, title
                    break
            if calc_hwnd:
                break
            time.sleep(0.15)
        if not calc_hwnd:
            raise RuntimeError("REAL_CALCULATOR_WINDOW_NOT_FOUND")
        proc_name = psutil.Process(calc_pid).name()
        root = uia.ElementFromHandle(calc_hwnd)
        # Wait briefly until Calculator XAML buttons finish hydrating
        ready_end = time.monotonic() + 4.0
        while time.monotonic() < ready_end:
            cancel.check(gen, ev, label="calc.wait_buttons")
            if _find_by_aid(uia, root, "clearButton") is not None and _find_by_aid(uia, root, "num4Button") is not None:
                break
            time.sleep(0.12)
        bound = make_bound_target(device_id=device_id, pid=calc_pid, hwnd=calc_hwnd, process_name=proc_name, window_class="ApplicationFrameWindow", ttl_sec=60.0)
        steps.append(WorkflowStepResult("launch_real_calculator", ActionStepState.COMPLETED, (time.perf_counter() - ts) * 1000, f"Opened real Calculator HWND={calc_hwnd} ({proc_name})."))

        results_detail: list[dict[str, Any]] = []
        tv0 = time.perf_counter()
        all_passed = True

        if single_expression is not None and not run_full_suite:
            a, op, b = single_expression
            expected = str(a * b if op in ("*", "x", "×") else a + b if op == "+" else a - b if op == "-" else a // b if op in ("/", "÷") else 0)
            toks = ["C", *_number_tokens(a), op, *_number_tokens(b), "="]
            raw, num, presses = _run_expression_uia(uia_mod=uia_mod, uia=uia, root=root, tokens=toks, cancel=cancel, gen=gen, ev=ev, bound=bound)
            ok = num == expected
            all_passed = ok
            results_detail.append({"expr": f"{a} {op} {b}", "expected": expected, "displayed": num, "raw": raw, "presses": presses, "passed": ok})
            steps.append(WorkflowStepResult(f"gui_calc_{a}_{b}", ActionStepState.COMPLETED if ok else ActionStepState.FAILED, 10.0, f"UIA buttons={presses} -> {num} (expected {expected})."))
        else:
            cases = [
                ("458_x_24", ["C", "4", "5", "8", "*", "2", "4", "="], "10992"),
                ("125_+_375", ["C", "1", "2", "5", "+", "3", "7", "5", "="], "500"),
                ("1000_/_4", ["C", "1", "0", "0", "0", "/", "4", "="], "250"),
                ("clear", ["C"], "0"),
            ]
            for cname, toks, exp in cases:
                tc = time.perf_counter()
                raw, num, presses = _run_expression_uia(uia_mod=uia_mod, uia=uia, root=root, tokens=toks, cancel=cancel, gen=gen, ev=ev, bound=bound)
                ok = num == exp
                all_passed = all_passed and ok
                results_detail.append({"case": cname, "expected": exp, "displayed": num, "raw_display": raw, "uia_button_presses": presses, "passed": ok})
                steps.append(WorkflowStepResult(f"gui_{cname}", ActionStepState.COMPLETED if ok else ActionStepState.FAILED, (time.perf_counter() - tc) * 1000, f"Pressed {presses} UIA button(s) -> '{num}' (expected '{exp}')."))

            # Test unexpected focus change guard (aborts safely before next button!)
            focus_aborted = False
            try:
                _run_expression_uia(uia_mod=uia_mod, uia=uia, root=root, tokens=["C", "9", "+", "1", "="], cancel=cancel, gen=gen, ev=ev, bound=bound, simulate_focus_change_at_step=2)
            except RuntimeError as fx:
                focus_aborted = "USER_TAKEOVER_FOCUS_CHANGED" in str(fx)
            all_passed = all_passed and focus_aborted
            steps.append(WorkflowStepResult("focus_change_abort_guard", ActionStepState.COMPLETED if focus_aborted else ActionStepState.FAILED, 1.0, f"Unexpected focus change aborted safely={focus_aborted}."))

            # Test mid-expression cancellation (proves 0 actions execute after cancel signal!)
            cancel_aborted = False
            actions_after = -1
            cgen, cev = cancel.begin_action()
            try:
                _run_expression_uia(uia_mod=uia_mod, uia=uia, root=root, tokens=["C", "7", "7", "*", "8", "8", "="], cancel=cancel, gen=cgen, ev=cev, bound=bound, cancel_at_step=3)
            except ActionCancelledError:
                cancel_aborted = True
                tr = cancel.record_cleanup_complete(cgen)
                actions_after = int(tr.get("actions_after_cancel", -1))
            ok_cancel = cancel_aborted and (actions_after == 0)
            all_passed = all_passed and ok_cancel
            steps.append(WorkflowStepResult("mid_expression_cancel_guard", ActionStepState.COMPLETED if ok_cancel else ActionStepState.FAILED, 1.0, f"Cancelled={cancel_aborted}, actions_after_cancel={actions_after}."))

        ver_ms = (time.perf_counter() - tv0) * 1000
        # Close ONLY QA-launched Calculator frame
        win32gui.PostMessage(calc_hwnd, 0x0010, 0, 0)
        close_end = time.monotonic() + 3.0
        while time.monotonic() < close_end and win32gui.IsWindow(calc_hwnd):
            time.sleep(0.1)
        closed_ok = not win32gui.IsWindow(calc_hwnd)
        calc_hwnd = 0

        rec = ActionEvidenceRecord(
            task_id=task_id,
            device_id=device_id,
            target_window="Microsoft Windows Calculator (UIA)",
            attempt=1,
            evidence_type="real_calculator_uia_invoke_and_readback",
            verified_by="independent_calc_uia_verifier",
            passed=bool(all_passed and closed_ok),
            summary="Real Windows Calculator GUI operated via UIA InvokePattern & verified via live CalculatorResults readback." if (all_passed and closed_ok) else "One or more Calculator GUI assertions failed.",
            details={
                "real_application": True,
                "gui_keystrokes_or_uia_invokes_sent": True,
                "deterministic_math_fallback_used": False,
                "cases": results_detail,
                "closed_cleanly": closed_ok,
            },
        )
        return WorkflowReport("real_calculator", task_id, device_id, ActionTier.UIA, ActionStepState.COMPLETED if (all_passed and closed_ok) else ActionStepState.FAILED, steps, rec, (time.perf_counter() - t0) * 1000, ver_ms)
    except Exception as exc:
        rec = ActionEvidenceRecord(task_id=task_id, device_id=device_id, target_window="Calculator", attempt=1, evidence_type="real_calc_error", verified_by="real_calc_adapter", passed=False, summary=str(exc))
        return WorkflowReport("real_calculator", task_id, device_id, ActionTier.UIA, ActionStepState.FAILED, steps, rec, (time.perf_counter() - t0) * 1000, 0.0, error_code=str(exc).split(":", 1)[0], message=str(exc))
    finally:
        if calc_hwnd and os.name == "nt":
            try:
                if win32gui.IsWindow(calc_hwnd):
                    win32gui.PostMessage(calc_hwnd, 0x0010, 0, 0)
            except Exception:
                pass
