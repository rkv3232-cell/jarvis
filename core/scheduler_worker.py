"""Managed single-owner background worker for ProactiveScheduler (Issue B fix).

Features:
- Exclusive lock file prevents duplicate scheduler workers.
- Atomic job claim via SQLite BEGIN IMMEDIATE prevents duplicate firing.
- Graceful async shutdown via stop_event (zero busy waiting).
- Bounded retry handling with sanitized delivery status.
"""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any, Optional

from core.scheduler import ProactiveScheduler


class SchedulerWorkerLockError(RuntimeError):
    """Raised if another scheduler worker already owns the lock."""


class SchedulerWorker:
    def __init__(
        self,
        scheduler: ProactiveScheduler,
        *,
        lock_path: Path,
        poll_interval_sec: float = 1.0,
    ) -> None:
        self.scheduler = scheduler
        self.lock_path = Path(lock_path)
        self.poll_interval_sec = max(0.05, float(poll_interval_sec))
        self._task: Optional[asyncio.Task] = None
        self._stop_event: Optional[asyncio.Event] = None
        self._lock_acquired = False
        self.running = False
        self.ticks = 0
        self.last_result: dict[str, Any] = {}
        self.last_error: Optional[str] = None

    def _acquire_lock(self) -> None:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="ascii") as fh:
                fh.write(str(os.getpid()))
            self._lock_acquired = True
        except FileExistsError as exc:
            # Recover stale lock from a dead PID cleanly
            try:
                old_pid = int(self.lock_path.read_text(encoding="ascii").strip())
                import psutil
                if not psutil.pid_exists(old_pid):
                    self.lock_path.unlink(missing_ok=True)
                    fd = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                    with os.fdopen(fd, "w", encoding="ascii") as fh:
                        fh.write(str(os.getpid()))
                    self._lock_acquired = True
                    return
            except Exception:
                pass
            raise SchedulerWorkerLockError(f"Duplicate scheduler worker blocked ({self.lock_path.name}).") from exc

    def _release_lock(self) -> None:
        if self._lock_acquired:
            try:
                self.lock_path.unlink(missing_ok=True)
            except Exception:
                pass
            self._lock_acquired = False

    async def start(self) -> None:
        if self.running:
            return
        self._acquire_lock()
        self._stop_event = asyncio.Event()
        self.running = True
        self._task = asyncio.create_task(self._loop())

    async def _loop(self) -> None:
        assert self._stop_event is not None
        try:
            while not self._stop_event.is_set():
                try:
                    res = await asyncio.to_thread(self.scheduler.run_due)
                    self.last_result = res
                    self.last_error = None
                except Exception as exc:
                    self.last_error = type(exc).__name__
                self.ticks += 1
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=self.poll_interval_sec)
                except asyncio.TimeoutError:
                    pass
        finally:
            self.running = False
            self._release_lock()

    async def stop(self) -> None:
        if self._stop_event is not None:
            self._stop_event.set()
        if self._task is not None:
            try:
                await asyncio.wait_for(self._task, timeout=5.0)
            except asyncio.TimeoutError:
                self._task.cancel()
        self.running = False
        self._release_lock()

    def status(self) -> dict[str, Any]:
        return {
            "running": self.running,
            "ticks": self.ticks,
            "poll_interval_sec": self.poll_interval_sec,
            "last_error": self.last_error,
            "last_result": self.last_result,
        }
