"""Thread-safe cancellation & push-to-interrupt registry preventing stale voice replies."""

from __future__ import annotations

import threading


class VoiceCancellationRegistry:
    """Monotonic generation token guard so interrupted voice turns can NEVER speak late."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._active_turn_id = 0
        self._cancelled_turns: set[int] = set()

    def start_turn(self) -> int:
        with self._lock:
            if self._active_turn_id:
                self._cancelled_turns.add(self._active_turn_id)
            self._active_turn_id += 1
            if len(self._cancelled_turns) > 200:
                oldest = min(self._cancelled_turns)
                self._cancelled_turns.discard(oldest)
            return self._active_turn_id

    def cancel_active(self) -> int:
        with self._lock:
            tid = self._active_turn_id
            if tid:
                self._cancelled_turns.add(tid)
            return tid

    def is_cancelled(self, turn_id: int) -> bool:
        with self._lock:
            return turn_id in self._cancelled_turns or (turn_id != self._active_turn_id)

    @property
    def active_turn_id(self) -> int:
        with self._lock:
            return self._active_turn_id
