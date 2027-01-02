"""Thread-safe Emergency Stop, pause/resume & split-latency cancellation controller (v1.0.0-rc4).

Separates three distinct measurements so signaling is never conflated with cleanup:
1. signal_latency_ms   — time to set the cancellation flag & bump generation
2. stop_latency_ms     — time until active execution acknowledges stop (zero actions after!)
3. cleanup_latency_ms  — time until pending resources (browser/window/frames) finish releasing
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any, Optional


class ActionCancelledError(InterruptedError):
    """Raised immediately at a cancellation checkpoint so zero subsequent side effects execute."""


@dataclass
class ActionRunTracker:
    generation: int
    event: threading.Event
    started_mono: float = field(default_factory=time.monotonic)
    cancel_signal_mono: Optional[float] = None
    stopped_mono: Optional[float] = None
    cleanup_done_mono: Optional[float] = None
    actions_executed: int = 0
    actions_after_cancel: int = 0
    checkpoint_log: list[dict[str, Any]] = field(default_factory=list)

    def mark_stopped(self) -> None:
        if self.stopped_mono is None:
            self.stopped_mono = time.monotonic()

    def mark_cleanup_done(self) -> None:
        if self.cleanup_done_mono is None:
            self.cleanup_done_mono = time.monotonic()

    def timing_report(self, *, signal_latency_ms: float = 0.0) -> dict[str, Any]:
        stop_ms: Optional[float] = None
        cleanup_ms: Optional[float] = None
        if self.cancel_signal_mono is not None and self.stopped_mono is not None:
            stop_ms = round(max(0.0, (self.stopped_mono - self.cancel_signal_mono) * 1000.0), 3)
        if self.cancel_signal_mono is not None and self.cleanup_done_mono is not None:
            cleanup_ms = round(max(0.0, (self.cleanup_done_mono - self.cancel_signal_mono) * 1000.0), 3)
        return {
            "signal_latency_ms": round(signal_latency_ms, 3),
            "stop_latency_ms": stop_ms,
            "cleanup_latency_ms": cleanup_ms,
            "actions_executed": self.actions_executed,
            "actions_after_cancel": self.actions_after_cancel,
            "checkpoints": self.checkpoint_log[-30:],
        }


class ActionCancellationController:
    """Provides monotonic action generations, pause/resume gates, and <50ms local signaling."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._generation = 0
        self._active_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()  # set = running, cleared = paused
        self._paused = False
        self._last_reason: Optional[str] = None
        self._last_signal_ms: float = 0.0
        self._last_cancel_mono: Optional[float] = None
        self._last_stop_ms: Optional[float] = None
        self._last_cleanup_ms: Optional[float] = None
        self._last_actions_after_cancel: int = 0
        self._active_tracker: Optional[ActionRunTracker] = None

    def begin_action(self) -> tuple[int, threading.Event]:
        with self._lock:
            self._generation += 1
            ev = threading.Event()
            self._active_event = ev
            self._paused = False
            self._pause_event.set()
            self._last_reason = None
            self._active_tracker = ActionRunTracker(generation=self._generation, event=ev)
            return self._generation, ev

    def current_tracker(self, generation: int) -> Optional[ActionRunTracker]:
        with self._lock:
            if self._active_tracker is not None and self._active_tracker.generation == generation:
                return self._active_tracker
            return None

    def pause(self) -> dict[str, Any]:
        with self._lock:
            self._paused = True
            self._pause_event.clear()
        return {"ok": True, "paused": True}

    def resume(self) -> dict[str, Any]:
        with self._lock:
            self._paused = False
            self._pause_event.set()
        return {"ok": True, "paused": False}

    def is_paused(self) -> bool:
        with self._lock:
            return self._paused

    def cancel_all(self, reason: str = "EMERGENCY_STOP") -> dict[str, Any]:
        t0 = time.perf_counter()
        mono = time.monotonic()
        with self._lock:
            self._generation += 1
            self._paused = False
            self._pause_event.set()  # unblock paused workers so they exit promptly!
            self._active_event.set()
            if self._active_tracker is not None and self._active_tracker.cancel_signal_mono is None:
                self._active_tracker.cancel_signal_mono = mono
            self._last_reason = reason
            self._last_cancel_mono = mono
            gen = self._generation
        sig_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        with self._lock:
            self._last_signal_ms = sig_ms
        return {
            "ok": True,
            "cancelled_generation": gen,
            "reason": reason,
            "signal_latency_ms": sig_ms,
            "cancelled_at_monotonic": round(mono, 6),
        }

    def is_cancelled(self, generation: int, ev: Optional[threading.Event] = None) -> bool:
        with self._lock:
            if generation != self._generation:
                return True
        return bool(ev is not None and ev.is_set())

    def check(self, generation: int, ev: Optional[threading.Event] = None, *, label: str = "") -> None:
        """Mandatory pre-side-effect checkpoint: blocks while paused, raises immediately if cancelled."""
        while self.is_paused():
            if self.is_cancelled(generation, ev):
                break
            self._pause_event.wait(timeout=0.05)

        if self.is_cancelled(generation, ev):
            tr = self.current_tracker(generation)
            if tr is not None:
                if tr.cancel_signal_mono is None:
                    tr.cancel_signal_mono = self._last_cancel_mono or time.monotonic()
                tr.mark_stopped()
                with self._lock:
                    self._last_stop_ms = round(max(0.0, (tr.stopped_mono - tr.cancel_signal_mono) * 1000.0), 3) if tr.stopped_mono else None
                tr.checkpoint_log.append({"label": label, "cancelled": True, "t": round(time.monotonic() - tr.started_mono, 4)})
            raise ActionCancelledError(f"Cancelled before action '{label or 'step'}'.")

    def record_action(self, generation: int, *, label: str = "") -> None:
        """Record an executed side effect (verifies actions_after_cancel remains 0!)."""
        tr = self.current_tracker(generation)
        if tr is None:
            return
        tr.actions_executed += 1
        if tr.cancel_signal_mono is not None or self.is_cancelled(generation, tr.event):
            tr.actions_after_cancel += 1
            with self._lock:
                self._last_actions_after_cancel = tr.actions_after_cancel
        tr.checkpoint_log.append({"label": label, "cancelled": False, "t": round(time.monotonic() - tr.started_mono, 4)})

    def record_cleanup_complete(self, generation: int) -> dict[str, Any]:
        tr = self.current_tracker(generation)
        if tr is None:
            return {"signal_latency_ms": self._last_signal_ms, "stop_latency_ms": self._last_stop_ms, "cleanup_latency_ms": None, "actions_after_cancel": 0}
        tr.mark_cleanup_done()
        report = tr.timing_report(signal_latency_ms=self._last_signal_ms)
        with self._lock:
            if report["stop_latency_ms"] is not None:
                self._last_stop_ms = report["stop_latency_ms"]
            if report["cleanup_latency_ms"] is not None:
                self._last_cleanup_ms = report["cleanup_latency_ms"]
            self._last_actions_after_cancel = tr.actions_after_cancel
        return report

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "generation": self._generation,
                "active_cancelled": self._active_event.is_set(),
                "paused": self._paused,
                "last_reason": self._last_reason,
                "last_signal_latency_ms": self._last_signal_ms,
                "last_stop_latency_ms": self._last_stop_ms,
                "last_cleanup_latency_ms": self._last_cleanup_ms,
                "last_actions_after_cancel": self._last_actions_after_cancel,
            }
