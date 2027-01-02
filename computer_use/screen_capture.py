"""Privacy-first one-shot window capture & local visual diff service (v1.0.0-rc3).

Guarantees:
- Continuous screen capture is HARD-LOCKED OFF.
- Checks ScreenPrivacyGuard at the EARLIEST boundary BEFORE capturing any pixel!
- Captures ONLY the explicitly selected window via Win32 PrintWindow / BitBlt (zero full-desktop dump).
- Zero local OCR/vision model downloads.
- Cloud vision upload remains BLOCKED until explicit consent + preview approval + verified zero-cost provider.
"""

from __future__ import annotations

import base64
import ctypes
import hashlib
import os
import struct
import time
import uuid
import zlib
from dataclasses import dataclass
from typing import Any, Optional

import numpy as np

from computer_use.screen_privacy import evaluate_capture_target, evaluate_cloud_vision_egress
from computer_use.window_inspector import WindowInspector


def _encode_png_rgb(rgb: np.ndarray) -> bytes:
    """Minimal zero-dependency PNG encoder using stdlib zlib + struct."""
    h, w, _ = rgb.shape
    raw_rows = b"".join(b"\x00" + rgb[y].tobytes() for y in range(h))

    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw_rows, 6)) + _chunk(b"IEND", b"")


@dataclass
class CapturedFrame:
    frame_id: str
    hwnd: int
    pid: int
    title: str
    width: int
    height: int
    sha256: str
    timestamp: str
    png_bytes: bytes
    rgb_array: np.ndarray


class ScreenCaptureService:
    """Manages one-shot window captures in RAM with explicit discard (zero disk retention)."""

    def __init__(self, inspector: Optional[WindowInspector] = None) -> None:
        self.inspector = inspector or WindowInspector()
        self._frames: dict[str, CapturedFrame] = {}

    def capture_window(
        self,
        hwnd: int,
        *,
        explicit_window_selected: bool = True,
        one_shot_only: bool = True,
    ) -> dict[str, Any]:
        if os.name != "nt":
            return {"ok": False, "error_code": "WINDOWS_ONLY", "message": "Window capture requires Windows OS."}
        meta = self.inspector.get_window_meta(hwnd)
        if not meta:
            return {"ok": False, "error_code": "WINDOW_NOT_FOUND", "message": "Selected window does not exist."}

        # Earliest privacy boundary: checks ONLY metadata (never reads contents first!)
        priv = evaluate_capture_target(
            window_title=meta["raw_title"],
            process_name=meta["process_name"],
            explicit_window_selected=explicit_window_selected,
            one_shot_only=one_shot_only,
        )
        if not priv.allowed:
            return {"ok": False, "error_code": priv.code, "message": priv.reason, "privacy": priv.to_dict()}

        import win32gui
        import win32ui

        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        w = max(1, right - left)
        h = max(1, bottom - top)
        if w > 3840 or h > 2160:
            return {"ok": False, "error_code": "WINDOW_TOO_LARGE"}

        hwnd_dc = None
        mfc_dc = None
        save_dc = None
        bmp = None
        try:
            hwnd_dc = win32gui.GetWindowDC(hwnd)
            mfc_dc = win32ui.CreateDCFromHandle(hwnd_dc)
            save_dc = mfc_dc.CreateCompatibleDC()
            bmp = win32ui.CreateBitmap()
            bmp.CreateCompatibleBitmap(mfc_dc, w, h)
            save_dc.SelectObject(bmp)

            # PW_RENDERFULLCONTENT = 2 (captures modern windows even when occluded)
            res = ctypes.windll.user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 2)
            if res == 0:
                ctypes.windll.user32.PrintWindow(hwnd, save_dc.GetSafeHdc(), 0)

            bmp_bits = bmp.GetBitmapBits(True)
            arr = np.frombuffer(bmp_bits, dtype=np.uint8).reshape((h, w, 4))
            # Convert BGRA -> RGB and cap preview width at 960px for low RAM usage on 8 GB laptop
            rgb = arr[:, :, [2, 1, 0]].copy()
            step = max(1, int(max(w, h) / 960))
            if step > 1:
                rgb = rgb[::step, ::step, :].copy()
            png = _encode_png_rgb(rgb)
            sha = hashlib.sha256(png).hexdigest()
            fid = f"frm-{uuid.uuid4().hex[:10]}"
            ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            # Retain at most 4 frames in RAM to prevent memory growth
            if len(self._frames) >= 4:
                oldest = next(iter(self._frames))
                self._frames.pop(oldest, None)
            frame = CapturedFrame(
                frame_id=fid,
                hwnd=int(hwnd),
                pid=int(meta["pid"]),
                title=meta["title"],
                width=int(rgb.shape[1]),
                height=int(rgb.shape[0]),
                sha256=sha,
                timestamp=ts,
                png_bytes=png,
                rgb_array=rgb,
            )
            self._frames[fid] = frame
            return {
                "ok": True,
                "frame_id": fid,
                "hwnd": frame.hwnd,
                "pid": frame.pid,
                "title": frame.title,
                "width": frame.width,
                "height": frame.height,
                "size_bytes": len(png),
                "sha256": sha,
                "timestamp": ts,
                "preview_base64": base64.b64encode(png).decode("ascii"),
                "continuous_capture": False,
                "cloud_vision_status": "BLOCKED",
                "privacy": priv.to_dict(),
            }
        except Exception as exc:
            return {"ok": False, "error_code": "CAPTURE_FAILED", "message": type(exc).__name__}
        finally:
            try:
                if bmp is not None:
                    win32gui.DeleteObject(bmp.GetHandle())
            except Exception:
                pass
            try:
                if save_dc is not None:
                    save_dc.DeleteDC()
                if mfc_dc is not None:
                    mfc_dc.DeleteDC()
                if hwnd_dc is not None:
                    win32gui.ReleaseDC(hwnd, hwnd_dc)
            except Exception:
                pass

    def compare_frames(self, frame_a_id: str, frame_b_id: str) -> dict[str, Any]:
        fa = self._frames.get(frame_a_id)
        fb = self._frames.get(frame_b_id)
        if not fa or not fb:
            return {"ok": False, "error_code": "FRAME_NOT_FOUND"}
        if fa.rgb_array.shape != fb.rgb_array.shape:
            return {"ok": False, "error_code": "DIMENSION_MISMATCH", "shape_a": fa.rgb_array.shape[:2], "shape_b": fb.rgb_array.shape[:2]}
        diff = np.abs(fa.rgb_array.astype(np.int16) - fb.rgb_array.astype(np.int16))
        changed_mask = np.any(diff > 12, axis=2)
        changed_pct = round(float(np.mean(changed_mask) * 100.0), 2)
        return {
            "ok": True,
            "frame_a": frame_a_id,
            "frame_b": frame_b_id,
            "same_hash": fa.sha256 == fb.sha256,
            "changed_pixel_pct": changed_pct,
            "meaningful_change": changed_pct >= 0.5,
        }

    def check_cloud_vision_request(
        self,
        frame_id: str,
        *,
        explicit_vision_consent: bool = False,
        preview_approved: bool = False,
    ) -> dict[str, Any]:
        f = self._frames.get(frame_id)
        if not f:
            return {"ok": False, "error_code": "FRAME_NOT_FOUND"}
        dec = evaluate_cloud_vision_egress(
            window_title=f.title,
            explicit_vision_consent=explicit_vision_consent,
            preview_approved=preview_approved,
            verified_zero_cost_vision_provider=False,  # honestly no free vision provider verified yet!
        )
        return {"ok": dec.allowed, "error_code": dec.code, "message": dec.reason, "decision": dec.to_dict()}

    def discard(self, frame_id: str) -> dict[str, Any]:
        existed = self._frames.pop(frame_id, None) is not None
        return {"ok": True, "frame_id": frame_id, "discarded": existed, "remaining_frames": len(self._frames)}

    def discard_all(self) -> int:
        n = len(self._frames)
        self._frames.clear()
        return n
