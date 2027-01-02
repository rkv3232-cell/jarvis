"""Thread-safe Emergency Stop & action cancellation controller (v1.0.0-rc3)."""

from __future__ import annotations

import threading
import time
from typing import Optional


class ActionCancellationController:
    """Provides monotonic action generations and <50ms local cancellation signaling."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._generation = 0
        self._active_event = threading.Event()
        self._last_reason: Optional[str] = None
        self._last_signal_ms: float = 0.0
        self._last_cancel_at: float = 0.0

    def begin_action(self) -> tuple[int, threading.Event]:
        with self._lock:
            self._generation += 1
            self._active_event = threading.Event()
            self._last_reason = None
            return self._generation, self._active_event

    def cancel_all(self, reason: str = "EMERGENCY_STOP") -> dict[str, object]:
        t0 = time.perf_counter()
        with self._lock:
            self._generation += 1
            self._active_event.set()
            # Swap in a fresh set event reference so already-started workers see cancellation immediately
            prev = self._active_event
            prev.set()
            self._last_reason = reason
            self._last_cancel_at = time.monotonic()
            gen = self._generation
        sig_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        with self._lock:
            self._last_signal_ms = sig_ms
        return {
            "ok": True,
            "cancelled_generation": gen,
            "reason": reason,
            "signal_latency_ms": sig_ms,
        }

    def is_cancelled(self, generation: int, ev: Optional[threading.Event] = None) -> bool:
        with self._lock:
            if generation != self._generation:
                return True
        return bool(ev is not None and ev.is_set())

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            return {
                "generation": self._generation,
                "active_cancelled": self._active_event.is_set(),
                "last_reason": self._last_reason,
                "last_signal_latency_ms": self._last_signal_ms,
            }
