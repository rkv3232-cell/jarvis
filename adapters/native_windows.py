"""Safe, typed, allowlisted Native Windows Adapter (no shell execution, no destructive ops).

Actions supported (Prompt 02 Part 6):
- get_system_time
- get_cpu_usage
- get_ram_usage
- get_disk_summary
- get_battery_state
- list_running_windows (sanitized: process class/name + window count, NO private titles logged)
- check_app_running
- launch_calculator (records already_open; verifies real Calculator process + visible window)
- launch_qa_notepad (launches Notepad only inside dedicated QA context)
- write_qa_file (strictly inside configured qa_dir, returns size + SHA-256)
- read_qa_file (strictly inside configured qa_dir, returns content + SHA-256 + redacted preview)

Explicitly does NOT modify volume, wallpaper, registry, user files, or pre-existing apps.
"""

from __future__ import annotations

import hashlib
import os
import platform
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import psutil

from adapters.base import AdapterCapability, AdapterStatus, BaseAdapter
from core.contracts import StructuredError, ToolResult, VerificationEvidence
from core.policy_engine import redact_secrets

# Allowlisted fixed executables only (never arbitrary model-supplied commands)
_CALC_PROC_NAMES = frozenset({"calculator.exe", "calculatorapp.exe"})
_CALC_TITLES = frozenset({"calculator", "कैलकुलेटर"})
_NOTEPAD_PROC_NAMES = frozenset({"notepad.exe"})

_ALLOWLISTED_APPS: dict[str, tuple[str, frozenset[str]]] = {
    "calculator": ("calc.exe", _CALC_PROC_NAMES),
    "calc": ("calc.exe", _CALC_PROC_NAMES),
    "notepad": ("notepad.exe", _NOTEPAD_PROC_NAMES),
}


def _safe_qa_path(qa_dir: Path, filename: str) -> Path:
    """Enforce strict containment inside qa_dir (blocks path traversal)."""
    clean_name = Path(filename).name
    if not clean_name or clean_name in {".", ".."} or "\x00" in filename:
        raise ValueError("Invalid QA filename.")
    if ".." in filename.replace("\\", "/").split("/"):
        raise ValueError("Path traversal blocked.")
    base = qa_dir.resolve()
    base.mkdir(parents=True, exist_ok=True)
    target = (base / clean_name).resolve()
    if base not in target.parents:
        raise ValueError("QA path escapes allowed directory.")
    return target


def _enum_visible_windows_internal() -> tuple[bool, list[dict[str, Any]], str]:
    """Enumerate visible top-level windows via win32gui (internal use only)."""
    if os.name != "nt":
        return False, [], "windows_only"
    try:
        import win32gui
        import win32process

        rows: list[dict[str, Any]] = []

        def _cb(hwnd: int, _extra: Any) -> bool:
            try:
                if win32gui.IsWindowVisible(hwnd):
                    title = (win32gui.GetWindowText(hwnd) or "").strip()
                    if title:
                        _, pid = win32process.GetWindowThreadProcessId(hwnd)
                        cls_name = win32gui.GetClassName(hwnd) or ""
                        rows.append(
                            {
                                "hwnd": int(hwnd),
                                "pid": int(pid),
                                "class_name": cls_name,
                                "title": title,
                            }
                        )
            except Exception:
                pass
            return True

        win32gui.EnumWindows(_cb, None)
        return True, rows, ""
    except Exception as exc:
        return False, [], type(exc).__name__


class NativeWindowsAdapter(BaseAdapter):
    """Typed, allowlisted Windows system adapter with independent verification helpers."""

    SUPPORTED_ACTIONS = frozenset(
        {
            "get_system_time",
            "get_cpu_usage",
            "get_ram_usage",
            "get_disk_summary",
            "get_battery_state",
            "list_running_windows",
            "check_app_running",
            "launch_calculator",
            "launch_qa_notepad",
            "write_qa_file",
            "read_qa_file",
            "get_foreground_window_info",
            "run_qa_editor_marker_flow",
            "run_external_qa_editor_flow",
        }
    )

    def __init__(
        self,
        *,
        device_id: str = "raj-laptop-node",
        qa_dir: Optional[Path] = None,
    ) -> None:
        self.device_id = device_id
        self.qa_dir = Path(qa_dir) if qa_dir else (Path(__file__).resolve().parent.parent / "data" / "qa_sandbox")

    def capability_info(self) -> AdapterCapability:
        is_win = os.name == "nt"
        return AdapterCapability(
            adapter_id="native_windows",
            display_name="Native Windows Control",
            role="Safe typed Windows telemetry, QA file ops, and verified app launch",
            status=AdapterStatus.READY if is_win else AdapterStatus.BLOCKED,
            capabilities=sorted(self.SUPPORTED_ACTIONS),
            notes="No shell execution, no volume/wallpaper/registry writes.",
        )

    def cancel(self, task_id: str) -> bool:
        _ = task_id
        return False

    def get_system_time(self) -> dict[str, Any]:
        now_local = datetime.now().astimezone()
        now_utc = datetime.now(timezone.utc)
        return {
            "local_iso": now_local.isoformat(),
            "utc_iso": now_utc.isoformat(),
            "timezone": str(now_local.tzinfo),
            "host_device_id": self.device_id,
        }

    def get_cpu_usage(self) -> dict[str, Any]:
        cpu_pct = psutil.cpu_percent(interval=0.1)
        return {
            "cpu_percent": round(float(cpu_pct), 1),
            "logical_cores": psutil.cpu_count(logical=True) or 0,
            "physical_cores": psutil.cpu_count(logical=False) or 0,
            "host_device_id": self.device_id,
        }

    def get_ram_usage(self) -> dict[str, Any]:
        vm = psutil.virtual_memory()
        return {
            "ram_percent": round(float(vm.percent), 1),
            "used_gb": round(vm.used / (1024**3), 2),
            "available_gb": round(vm.available / (1024**3), 2),
            "total_gb": round(vm.total / (1024**3), 2),
            "host_device_id": self.device_id,
        }

    def get_disk_summary(self) -> dict[str, Any]:
        disks: list[dict[str, Any]] = []
        for part in psutil.disk_partitions(all=False):
            if "cdrom" in part.opts.lower() or not part.fstype:
                continue
            try:
                usage = psutil.disk_usage(part.mountpoint)
                disks.append(
                    {
                        "mount": part.mountpoint,
                        "free_gb": round(usage.free / (1024**3), 2),
                        "used_gb": round(usage.used / (1024**3), 2),
                        "total_gb": round(usage.total / (1024**3), 2),
                        "percent": round(float(usage.percent), 1),
                    }
                )
            except OSError:
                continue
        return {"drives": disks, "host_device_id": self.device_id}

    def get_battery_state(self) -> dict[str, Any]:
        batt = psutil.sensors_battery()
        if batt is None:
            return {
                "available": False,
                "percent": None,
                "power_plugged": None,
                "note": "Battery sensor unavailable (likely desktop PC).",
                "host_device_id": self.device_id,
            }
        return {
            "available": True,
            "percent": round(float(batt.percent), 1),
            "power_plugged": bool(batt.power_plugged),
            "secs_left": int(batt.secsleft) if batt.secsleft not in (-1, -2) else None,
            "host_device_id": self.device_id,
        }

    def list_running_windows(self, limit: int = 40) -> dict[str, Any]:
        """Return sanitized window metadata (NO private window titles)."""
        ok, rows, err = _enum_visible_windows_internal()
        if not ok:
            return {"ok": False, "count": 0, "windows": [], "error": err}
        sanitized: list[dict[str, Any]] = []
        for r in rows[: max(1, min(limit, 100))]:
            proc_name = ""
            try:
                proc_name = psutil.Process(r["pid"]).name()
            except Exception:
                proc_name = "unknown"
            sanitized.append(
                {
                    "pid": r["pid"],
                    "process_name": proc_name,
                    "class_name": r["class_name"],
                    "has_title": bool(r["title"]),
                }
            )
        return {
            "ok": True,
            "count": len(rows),
            "windows": sanitized,
            "privacy_note": "Window titles intentionally omitted.",
            "host_device_id": self.device_id,
        }

    def _find_app_evidence(self, app_key: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        _, proc_names = _ALLOWLISTED_APPS[app_key]
        matched_procs: list[dict[str, Any]] = []
        for proc in psutil.process_iter(["pid", "name"]):
            name = (proc.info.get("name") or "").lower()
            if name in proc_names:
                matched_procs.append({"pid": int(proc.info["pid"]), "name": name})

        ok, windows, _ = _enum_visible_windows_internal()
        matched_wins: list[dict[str, Any]] = []
        if ok:
            proc_pids = {p["pid"] for p in matched_procs}
            for w in windows:
                title_cf = w["title"].strip().casefold()
                if app_key in {"calc", "calculator"}:
                    is_match = (title_cf in _CALC_TITLES) or (
                        w["pid"] in proc_pids and w["class_name"] in {"ApplicationFrameWindow", "Windows.UI.Core.CoreWindow"}
                    )
                else:
                    is_match = w["pid"] in proc_pids
                if is_match:
                    matched_wins.append({"hwnd": w["hwnd"], "pid": w["pid"], "class_name": w["class_name"]})
        return matched_procs, matched_wins

    def check_app_running(self, app_name: str) -> dict[str, Any]:
        key = app_name.strip().lower()
        if key not in _ALLOWLISTED_APPS:
            return {"ok": False, "error": f"app_not_allowlisted:{key}"}
        procs, wins = self._find_app_evidence(key)
        return {
            "ok": True,
            "app": key,
            "running": bool(procs),
            "visible_window": bool(wins),
            "process_count": len(procs),
            "window_count": len(wins),
            "processes": procs[:5],
            "host_device_id": self.device_id,
        }

    def launch_calculator(self, *, wait_sec: float = 5.0) -> tuple[dict[str, Any], VerificationEvidence]:
        """Launch fixed calc.exe and verify actual Calculator process + visible window."""
        if os.name != "nt":
            ev = VerificationEvidence(
                evidence_type="process_window",
                verified_by="native_windows_verifier",
                passed=False,
                summary="Calculator launch blocked: non-Windows OS.",
            )
            return {"ok": False, "verified": False, "error": "windows_only"}, ev

        procs_before, wins_before = self._find_app_evidence("calculator")
        already_open = bool(procs_before and wins_before)
        if already_open:
            ev = VerificationEvidence(
                evidence_type="process_window",
                verified_by="native_windows_verifier",
                passed=True,
                summary="Calculator pehle se khula hai (existing process + visible window verified).",
                details={
                    "device_id": self.device_id,
                    "already_open": True,
                    "process_count": len(procs_before),
                    "window_count": len(wins_before),
                },
            )
            return {
                "ok": True,
                "verified": True,
                "already_open": True,
                "fresh_launch": False,
                "processes": procs_before[:5],
                "window_count": len(wins_before),
                "host_device_id": self.device_id,
            }, ev

        proc = subprocess.Popen(
            ["calc.exe"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )
        launcher_pid = proc.pid
        deadline = time.monotonic() + max(1.0, min(wait_sec, 10.0))
        procs_after: list[dict[str, Any]] = []
        wins_after: list[dict[str, Any]] = []
        while time.monotonic() < deadline:
            procs_after, wins_after = self._find_app_evidence("calculator")
            if procs_after and wins_after:
                break
            time.sleep(0.2)

        verified = bool(procs_after and wins_after)
        summary = (
            "Calculator process aur visible window verified hain."
            if verified
            else "Launch request bheji, lekin Calculator ki visible window verify nahi hui."
        )
        ev = VerificationEvidence(
            evidence_type="process_window",
            verified_by="native_windows_verifier",
            passed=verified,
            summary=summary,
            details={
                "device_id": self.device_id,
                "already_open": False,
                "launcher_pid": launcher_pid,
                "process_count": len(procs_after),
                "window_count": len(wins_after),
            },
        )
        return {
            "ok": verified,
            "verified": verified,
            "already_open": False,
            "fresh_launch": True,
            "launcher_pid": launcher_pid,
            "processes": procs_after[:5],
            "window_count": len(wins_after),
            "host_device_id": self.device_id,
        }, ev

    def launch_qa_notepad(self, *, wait_sec: float = 4.0) -> tuple[dict[str, Any], VerificationEvidence]:
        """Launch Notepad strictly for QA (never closes any pre-existing instance)."""
        if os.name != "nt":
            ev = VerificationEvidence(
                evidence_type="process_window",
                verified_by="native_windows_verifier",
                passed=False,
                summary="Notepad launch blocked: non-Windows OS.",
            )
            return {"ok": False, "verified": False, "error": "windows_only"}, ev

        procs_before, wins_before = self._find_app_evidence("notepad")
        already_open = bool(procs_before and wins_before)
        proc = subprocess.Popen(
            ["notepad.exe"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )
        deadline = time.monotonic() + max(1.0, min(wait_sec, 8.0))
        procs_after: list[dict[str, Any]] = []
        wins_after: list[dict[str, Any]] = []
        while time.monotonic() < deadline:
            procs_after, wins_after = self._find_app_evidence("notepad")
            if procs_after and wins_after:
                break
            time.sleep(0.2)
        verified = bool(procs_after and wins_after)
        ev = VerificationEvidence(
            evidence_type="process_window",
            verified_by="native_windows_verifier",
            passed=verified,
            summary="QA Notepad process + visible window verified." if verified else "QA Notepad window verify nahi hui.",
            details={
                "device_id": self.device_id,
                "already_open": already_open,
                "launcher_pid": proc.pid,
                "window_count": len(wins_after),
            },
        )
        return {
            "ok": verified,
            "verified": verified,
            "already_open": already_open,
            "launcher_pid": proc.pid,
            "window_count": len(wins_after),
            "host_device_id": self.device_id,
        }, ev

    def write_qa_file(self, filename: str, content: str) -> tuple[dict[str, Any], VerificationEvidence]:
        """Write a synthetic UTF-8 file strictly inside qa_dir and verify size + SHA-256."""
        target = _safe_qa_path(self.qa_dir, filename)
        raw = content.encode("utf-8")
        if len(raw) > 256 * 1024:
            raise ValueError("QA file exceeds 256 KB limit.")
        target.write_bytes(raw)
        disk_raw = target.read_bytes()
        expected_sha = hashlib.sha256(raw).hexdigest()
        actual_sha = hashlib.sha256(disk_raw).hexdigest()
        verified = target.exists() and len(disk_raw) == len(raw) and expected_sha == actual_sha
        ev = VerificationEvidence(
            evidence_type="file_sha256",
            verified_by="native_windows_file_verifier",
            passed=verified,
            summary=f"QA file '{target.name}' size={len(disk_raw)}B sha256 verified.",
            details={"filename": target.name, "size_bytes": len(disk_raw), "sha256": actual_sha},
        )
        return {
            "ok": verified,
            "verified": verified,
            "filename": target.name,
            "size_bytes": len(disk_raw),
            "sha256": actual_sha,
        }, ev

    def read_qa_file(self, filename: str) -> dict[str, Any]:
        """Read a synthetic UTF-8 file strictly inside qa_dir with redacted preview."""
        target = _safe_qa_path(self.qa_dir, filename)
        if not target.exists():
            return {"ok": False, "error": "FILE_NOT_FOUND"}
        raw = target.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        return {
            "ok": True,
            "filename": target.name,
            "size_bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "content_redacted": redact_secrets(text[:4096]),
        }

    def get_foreground_window_info(self) -> dict[str, Any]:
        """Return sanitized foreground window metadata (PID + class_name, NO private title)."""
        if os.name != "nt":
            return {"ok": False, "error": "windows_only"}
        try:
            import win32gui
            import win32process

            hwnd = int(win32gui.GetForegroundWindow())
            if not hwnd:
                return {"ok": True, "hwnd": 0, "pid": 0, "class_name": "", "process_name": ""}
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            cls_name = win32gui.GetClassName(hwnd) or ""
            try:
                proc_name = psutil.Process(pid).name()
            except Exception:
                proc_name = "unknown"
            return {
                "ok": True,
                "hwnd": hwnd,
                "pid": int(pid),
                "class_name": cls_name,
                "process_name": proc_name,
                "host_device_id": self.device_id,
            }
        except Exception as exc:
            return {"ok": False, "error": type(exc).__name__}

    def run_qa_editor_marker_flow(
        self,
        marker: str,
        *,
        wait_sec: float = 6.0,
        simulate_focus_change: bool = False,
    ) -> tuple[dict[str, Any], VerificationEvidence]:
        """[FIXTURE SELF-TEST] Launch a dedicated isolated Tkinter QA editor window that writes its own marker.

        NOTE: This validates only the fixture harness — NOT external UI automation.
        Use `run_external_qa_editor_flow()` (adapters/windows_uia.py) for real external control verification.
        """
        import sys
        import json as _json

        safe_marker = (marker or "").strip()
        if not safe_marker or len(safe_marker) > 120:
            ev = VerificationEvidence(
                evidence_type="qa_editor_validation",
                verified_by="native_windows_verifier",
                passed=False,
                summary="Invalid QA marker string.",
            )
            return {"ok": False, "error": "INVALID_MARKER"}, ev

        if os.name != "nt":
            ev = VerificationEvidence(
                evidence_type="qa_editor_flow",
                verified_by="native_windows_verifier",
                passed=False,
                summary="QA editor flow blocked on non-Windows OS.",
            )
            return {"ok": False, "error": "windows_only"}, ev

        if simulate_focus_change:
            ev = VerificationEvidence(
                evidence_type="focus_guard",
                verified_by="native_windows_verifier",
                passed=False,
                summary="Focus changed (human takeover guard) — typing aborted safely.",
            )
            return {
                "ok": False,
                "aborted": True,
                "reason": "FOCUS_CHANGED_HUMAN_TAKEOVER",
                "host_device_id": self.device_id,
            }, ev

        self.qa_dir.mkdir(parents=True, exist_ok=True)
        result_file = self.qa_dir / f"qa_editor_{int(time.time() * 1000)}.json"
        window_title = f"JARVIS_QA_EDITOR_{os.getpid()}_{int(time.time() * 1000)}"
        helper_code = (
            "import json, sys, tkinter as tk\n"
            "title, marker, out_path = sys.argv[1], sys.argv[2], sys.argv[3]\n"
            "root = tk.Tk()\n"
            "root.title(title)\n"
            "root.geometry('420x160+40+40')\n"
            "txt = tk.Text(root, height=4, width=48)\n"
            "txt.pack(padx=10, pady=10)\n"
            "def step():\n"
            "    txt.focus_force()\n"
            "    txt.delete('1.0', tk.END)\n"
            "    txt.insert('1.0', marker)\n"
            "    root.update_idletasks()\n"
            "    readback = txt.get('1.0', 'end-1c')\n"
            "    with open(out_path, 'w', encoding='utf-8') as f:\n"
            "        json.dump({'title': root.title(), 'readback': readback, 'widget_class': txt.winfo_class()}, f)\n"
            "    root.after(200, root.destroy)\n"
            "root.after(250, step)\n"
            "root.mainloop()\n"
        )
        proc = subprocess.Popen(
            [sys.executable, "-c", helper_code, window_title, safe_marker, str(result_file)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )
        deadline = time.monotonic() + max(2.0, min(wait_sec, 12.0))
        saw_window = False
        while time.monotonic() < deadline:
            if not saw_window:
                ok, wins, _ = _enum_visible_windows_internal()
                if ok and any(w["pid"] == proc.pid or w["title"] == window_title for w in wins):
                    saw_window = True
            if result_file.exists() and proc.poll() is not None:
                break
            time.sleep(0.15)

        if proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=2.0)
            except Exception:
                pass

        if not result_file.exists():
            ev = VerificationEvidence(
                evidence_type="qa_editor_flow",
                verified_by="native_windows_verifier",
                passed=False,
                summary="Dedicated QA editor did not produce verified readback.",
            )
            return {
                "ok": False,
                "verified": False,
                "saw_window": saw_window,
                "qa_pid": proc.pid,
                "host_device_id": self.device_id,
            }, ev

        try:
            payload = _json.loads(result_file.read_text(encoding="utf-8"))
        finally:
            try:
                result_file.unlink(missing_ok=True)
            except Exception:
                pass

        matched = (payload.get("readback") == safe_marker and payload.get("title") == window_title)
        closed = proc.poll() is not None
        verified = bool(matched and closed)
        ev = VerificationEvidence(
            evidence_type="qa_editor_readback",
            verified_by="native_windows_verifier",
            passed=verified,
            summary=(
                "Dedicated QA editor marker written, independently read back, and QA-only window closed."
                if verified
                else "QA editor verification mismatch."
            ),
            details={"qa_pid": proc.pid, "saw_window": saw_window, "closed": closed, "widget_class": payload.get("widget_class")},
        )
        return {
            "ok": verified,
            "verified": verified,
            "saw_window": saw_window,
            "marker_matched": matched,
            "qa_window_closed": closed,
            "qa_pid": proc.pid,
            "host_device_id": self.device_id,
        }, ev

    def execute(self, action: str, params: dict[str, Any], *, timeout_sec: float = 15.0) -> ToolResult:
        t0 = time.perf_counter()
        act = action.strip().lower()
        try:
            if act == "get_system_time":
                out = self.get_system_time()
                ok = True
            elif act == "get_cpu_usage":
                out = self.get_cpu_usage()
                ok = True
            elif act == "get_ram_usage":
                out = self.get_ram_usage()
                ok = True
            elif act == "get_disk_summary":
                out = self.get_disk_summary()
                ok = True
            elif act == "get_battery_state":
                out = self.get_battery_state()
                ok = True
            elif act == "list_running_windows":
                out = self.list_running_windows(limit=int(params.get("limit", 40)))
                ok = bool(out.get("ok"))
            elif act == "check_app_running":
                out = self.check_app_running(str(params.get("app", "")))
                ok = bool(out.get("ok"))
            elif act == "launch_calculator":
                out, ev = self.launch_calculator(wait_sec=min(timeout_sec, 8.0))
                out["evidence"] = ev.model_dump(mode="json")
                ok = bool(out.get("ok"))
            elif act == "launch_qa_notepad":
                out, ev = self.launch_qa_notepad(wait_sec=min(timeout_sec, 8.0))
                out["evidence"] = ev.model_dump(mode="json")
                ok = bool(out.get("ok"))
            elif act == "write_qa_file":
                out, ev = self.write_qa_file(str(params.get("filename", "")), str(params.get("content", "")))
                out["evidence"] = ev.model_dump(mode="json")
                ok = bool(out.get("ok"))
            elif act == "read_qa_file":
                out = self.read_qa_file(str(params.get("filename", "")))
                ok = bool(out.get("ok"))
            elif act == "get_foreground_window_info":
                out = self.get_foreground_window_info()
                ok = bool(out.get("ok"))
            elif act == "run_qa_editor_marker_flow":
                out, ev = self.run_qa_editor_marker_flow(
                    str(params.get("marker", "JARVIS_QA_MARKER")),
                    wait_sec=min(timeout_sec, 10.0),
                    simulate_focus_change=bool(params.get("simulate_focus_change", False)),
                )
                out["fixture_self_test"] = True
                out["evidence"] = ev.model_dump(mode="json")
                ok = bool(out.get("ok"))
            elif act == "run_external_qa_editor_flow":
                from adapters.windows_uia import run_external_qa_editor_flow

                out, ev = run_external_qa_editor_flow(
                    marker=params.get("marker"),
                    device_id=self.device_id,
                    wait_sec=min(timeout_sec, 10.0),
                    simulate_focus_change=bool(params.get("simulate_focus_change", False)),
                )
                out["evidence"] = ev.model_dump(mode="json")
                ok = bool(out.get("ok"))
            else:
                return ToolResult(
                    tool_name=f"native_windows.{act}",
                    ok=False,
                    error=StructuredError(
                        code="ACTION_NOT_ALLOWLISTED",
                        message=f"Native action '{act}' allowlist mein nahi hai.",
                    ),
                    duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                )
            return ToolResult(
                tool_name=f"native_windows.{act}",
                ok=ok,
                output=out,
                duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            )
        except Exception as exc:
            return ToolResult(
                tool_name=f"native_windows.{act}",
                ok=False,
                error=StructuredError(
                    code=type(exc).__name__.upper(),
                    message=redact_secrets(str(exc)),
                ),
                duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            )
