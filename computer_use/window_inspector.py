"""Real Win32 Window Inspector, safe control enumerator & extended telemetry (v1.0.0-rc3)."""

from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from typing import Any

import psutil

from computer_use.screen_privacy import is_protected_target


class WindowInspector:
    """Privacy-safe Win32 window & control inspector (never leaks protected titles/passwords)."""

    def _is_win(self) -> bool:
        return os.name == "nt"

    def list_safe_windows(self, *, max_items: int = 60) -> list[dict[str, Any]]:
        if not self._is_win():
            return []
        import win32gui
        import win32process

        rows: list[dict[str, Any]] = []

        def _cb(hwnd: int, _extra: Any) -> bool:
            if len(rows) >= max_items:
                return False
            try:
                if not win32gui.IsWindowVisible(hwnd):
                    return True
                title = (win32gui.GetWindowText(hwnd) or "").strip()
                if not title:
                    return True
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                proc_name = ""
                try:
                    proc_name = psutil.Process(pid).name()
                except Exception:
                    proc_name = "unknown"
                blocked, reason = is_protected_target(title, proc_name)
                rect = win32gui.GetWindowRect(hwnd)
                w = max(0, rect[2] - rect[0])
                h = max(0, rect[3] - rect[1])
                if w < 20 or h < 20:
                    return True
                rows.append(
                    {
                        "hwnd": int(hwnd),
                        "pid": int(pid),
                        "process_name": proc_name,
                        "title": "[REDACTED_PROTECTED_WINDOW]" if blocked else title[:120],
                        "class_name": win32gui.GetClassName(hwnd) or "",
                        "width": w,
                        "height": h,
                        "protected": blocked,
                        "protection_reason": reason if blocked else "",
                        "is_minimized": bool(win32gui.IsIconic(hwnd)),
                    }
                )
            except Exception:
                pass
            return True

        win32gui.EnumWindows(_cb, None)
        return rows

    def get_window_meta(self, hwnd: int) -> dict[str, Any] | None:
        if not self._is_win():
            return None
        import win32gui
        import win32process

        try:
            if not win32gui.IsWindow(hwnd):
                return None
            title = (win32gui.GetWindowText(hwnd) or "").strip()
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            proc_name = ""
            try:
                proc_name = psutil.Process(pid).name()
            except Exception:
                proc_name = "unknown"
            blocked, reason = is_protected_target(title, proc_name)
            rect = win32gui.GetWindowRect(hwnd)
            return {
                "hwnd": int(hwnd),
                "pid": int(pid),
                "process_name": proc_name,
                "raw_title": title,
                "title": "[REDACTED_PROTECTED_WINDOW]" if blocked else title[:120],
                "class_name": win32gui.GetClassName(hwnd) or "",
                "width": max(0, rect[2] - rect[0]),
                "height": max(0, rect[3] - rect[1]),
                "protected": blocked,
                "protection_reason": reason,
                "visible": bool(win32gui.IsWindowVisible(hwnd)),
                "minimized": bool(win32gui.IsIconic(hwnd)),
            }
        except Exception:
            return None

    def get_foreground_info(self) -> dict[str, Any]:
        if not self._is_win():
            return {"ok": False, "error_code": "WINDOWS_ONLY"}
        import win32gui

        hwnd = int(win32gui.GetForegroundWindow() or 0)
        if not hwnd:
            return {"ok": False, "hwnd": 0}
        meta = self.get_window_meta(hwnd)
        if not meta:
            return {"ok": False, "hwnd": hwnd}
        meta.pop("raw_title", None)
        return {"ok": True, **meta}

    def window_action(self, hwnd: int, action: str) -> dict[str, Any]:
        if not self._is_win():
            return {"ok": False, "error_code": "WINDOWS_ONLY"}
        import win32con
        import win32gui

        meta = self.get_window_meta(hwnd)
        if not meta:
            return {"ok": False, "error_code": "WINDOW_NOT_FOUND"}
        if meta["protected"]:
            return {"ok": False, "error_code": "PROTECTED_TARGET_BLOCKED", "message": meta["protection_reason"]}

        act = action.strip().lower()
        try:
            if act == "focus":
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                win32gui.SetForegroundWindow(hwnd)
                verified = int(win32gui.GetForegroundWindow() or 0) == int(hwnd)
                return {"ok": True, "action": "focus", "hwnd": int(hwnd), "foreground_matched": verified}
            if act == "minimize":
                win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
                return {"ok": True, "action": "minimize", "hwnd": int(hwnd), "is_minimized": bool(win32gui.IsIconic(hwnd))}
            if act == "maximize":
                win32gui.ShowWindow(hwnd, win32con.SW_MAXIMIZE)
                return {"ok": True, "action": "maximize", "hwnd": int(hwnd), "is_minimized": bool(win32gui.IsIconic(hwnd))}
            if act == "restore":
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                return {"ok": True, "action": "restore", "hwnd": int(hwnd), "is_minimized": bool(win32gui.IsIconic(hwnd))}
            return {"ok": False, "error_code": "UNSUPPORTED_WINDOW_ACTION"}
        except Exception as exc:
            return {"ok": False, "error_code": "WINDOW_ACTION_FAILED", "message": type(exc).__name__}

    def enumerate_controls(self, hwnd: int, *, max_controls: int = 40) -> dict[str, Any]:
        """Enumerate safe child controls (NEVER reads password fields or protected windows)."""
        if not self._is_win():
            return {"ok": False, "error_code": "WINDOWS_ONLY"}
        import win32con
        import win32gui

        meta = self.get_window_meta(hwnd)
        if not meta:
            return {"ok": False, "error_code": "WINDOW_NOT_FOUND"}
        if meta["protected"]:
            return {"ok": False, "error_code": "PROTECTED_TARGET_BLOCKED", "message": meta["protection_reason"]}

        controls: list[dict[str, Any]] = []

        def _cb(child: int, _extra: Any) -> bool:
            if len(controls) >= max_controls:
                return False
            try:
                cls = win32gui.GetClassName(child) or ""
                style = int(win32gui.GetWindowLong(child, win32con.GWL_STYLE))
                is_password = (cls.lower() == "edit") and bool(style & 0x0020)  # ES_PASSWORD
                raw_txt = "" if is_password else (win32gui.GetWindowText(child) or "")[:80]
                rect = win32gui.GetWindowRect(child)
                controls.append(
                    {
                        "hwnd": int(child),
                        "class_name": cls,
                        "role": "password_redacted" if is_password else ("edit" if cls.lower() == "edit" else ("button" if cls.lower() == "button" else cls.lower())),
                        "name": "[REDACTED_PASSWORD]" if is_password else raw_txt,
                        "enabled": bool(win32gui.IsWindowEnabled(child)),
                        "visible": bool(win32gui.IsWindowVisible(child)),
                        "rect": {"x": rect[0], "y": rect[1], "w": max(0, rect[2] - rect[0]), "h": max(0, rect[3] - rect[1])},
                    }
                )
            except Exception:
                pass
            return True

        win32gui.EnumChildWindows(hwnd, _cb, None)
        return {"ok": True, "hwnd": int(hwnd), "title": meta["title"], "count": len(controls), "controls": controls}

    def get_system_telemetry_extended(self) -> dict[str, Any]:
        """Real local telemetry: CPU, RAM, Battery, Disk, Display info, and time."""
        cpu = psutil.cpu_percent(interval=0.05)
        vm = psutil.virtual_memory()
        batt = psutil.sensors_battery()
        disks = []
        for part in psutil.disk_partitions(all=False):
            try:
                usage = psutil.disk_usage(part.mountpoint)
                disks.append(
                    {
                        "mount": part.mountpoint,
                        "free_gb": round(usage.free / (1024**3), 2),
                        "total_gb": round(usage.total / (1024**3), 2),
                        "percent": usage.percent,
                    }
                )
            except Exception:
                continue

        displays: list[dict[str, Any]] = []
        if self._is_win():
            try:
                import win32api

                for idx, mon in enumerate(win32api.EnumDisplayMonitors()):
                    info = win32api.GetMonitorInfo(mon[0])
                    r = info.get("Monitor", (0, 0, 0, 0))
                    displays.append(
                        {
                            "index": idx,
                            "width": r[2] - r[0],
                            "height": r[3] - r[1],
                            "primary": bool(info.get("Flags", 0) & 1),
                        }
                    )
            except Exception:
                pass

        return {
            "ok": True,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "local_time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "cpu_percent": round(float(cpu), 1),
            "ram_percent": round(float(vm.percent), 1),
            "ram_available_gb": round(vm.available / (1024**3), 2),
            "ram_total_gb": round(vm.total / (1024**3), 2),
            "battery": (
                {"percent": round(float(batt.percent), 1), "plugged_in": bool(batt.power_plugged)}
                if batt is not None
                else None
            ),
            "disks": disks[:6],
            "displays": displays,
            "audio_note": "App-level Web Audio GainNode controlled separately; system volume untouched.",
        }
