"""Thread-safe, leak-free SQLite WAL connection pool with synchronized cross-thread shutdown.

Why v0.5.1 rewrite:
- Previously, connections used default check_same_thread=True and close_all() swallowed
  ProgrammingError when closing worker-thread connections from the main thread, leaving
  worker handles open (`still open after close_all: 1`) and causing WinError 32 on Windows
  temporary directory cleanup.

v0.5.1 guarantees:
- Explicit entry ownership keyed by thread_id, with per-entry RLock and generation tracking.
- Synchronized cross-thread close_all(): rolls back open transactions, closes every handle
  under its own lock, clears all stale references, marks pool closed, and surfaces close errors
  instead of silently swallowing them.
- Post-close get() fails fast with RuntimeError until reopen() is explicitly called.
- Preserves WAL durability, busy_timeout, foreign keys, and fast per-thread reuse.
"""

from __future__ import annotations

import sqlite3
import threading
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class _PoolEntry:
    con: sqlite3.Connection
    thread_id: int
    generation: int
    lock: threading.RLock = field(default_factory=threading.RLock)
    closed: bool = False


class SQLiteConnectionPool:
    """Thread-local SQLite WAL connection cache with real cross-thread close_all()."""

    def __init__(self, db_path: Path, *, busy_timeout_ms: int = 5000) -> None:
        self.db_path = Path(db_path)
        self.busy_timeout_ms = int(busy_timeout_ms)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._lock = threading.RLock()
        self._entries: dict[int, _PoolEntry] = {}
        self._generation: int = 1
        self._closed: bool = False

    @property
    def is_closed(self) -> bool:
        with self._lock:
            return self._closed

    def active_count(self) -> int:
        with self._lock:
            return sum(1 for e in self._entries.values() if not e.closed)

    def reopen(self) -> None:
        """Explicitly allow fresh connections after a prior close_all() (restart cycle)."""
        with self._lock:
            if not self._closed:
                return
            self._closed = False
            self._generation += 1
            if hasattr(self._local, "entry"):
                self._local.entry = None

    def get(self) -> sqlite3.Connection:
        tid = threading.get_ident()
        with self._lock:
            if self._closed:
                raise RuntimeError(f"SQLiteConnectionPool is closed: {self.db_path.name}")
            gen = self._generation
            cached: _PoolEntry | None = getattr(self._local, "entry", None)
            if cached is not None and not cached.closed and cached.generation == gen and cached.thread_id == tid:
                return cached.con
            existing = self._entries.get(tid)
            if existing is not None and not existing.closed and existing.generation == gen:
                self._local.entry = existing
                return existing.con

        con = sqlite3.connect(
            str(self.db_path),
            timeout=max(1.0, self.busy_timeout_ms / 1000.0),
            isolation_level=None,  # Explicit BEGIN IMMEDIATE transactions
            check_same_thread=False,  # Safe: synchronized cross-thread close under entry.lock
        )
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode = WAL;")
        con.execute(f"PRAGMA busy_timeout = {self.busy_timeout_ms};")
        con.execute("PRAGMA synchronous = NORMAL;")
        con.execute("PRAGMA foreign_keys = ON;")

        with self._lock:
            if self._closed or self._generation != gen:
                try:
                    con.close()
                finally:
                    raise RuntimeError(f"SQLiteConnectionPool closed during connect: {self.db_path.name}")
            entry = _PoolEntry(con=con, thread_id=tid, generation=gen)
            self._entries[tid] = entry
            self._local.entry = entry
            return con

    def close_all(self) -> int:
        """Close every owned connection (including worker threads). Idempotent and loud on error."""
        with self._lock:
            self._closed = True
            self._generation += 1
            entries = list(self._entries.values())
            self._entries.clear()
            if hasattr(self._local, "entry"):
                self._local.entry = None

        closed_count = 0
        errors: list[Exception] = []
        for entry in entries:
            with entry.lock:
                if entry.closed:
                    continue
                entry.closed = True
                try:
                    if entry.con.in_transaction:
                        entry.con.execute("ROLLBACK;")
                except Exception as exc:
                    errors.append(RuntimeError(f"Rollback failed ({self.db_path.name}, tid={entry.thread_id}): {exc}"))
                try:
                    entry.con.close()
                    closed_count += 1
                except Exception as exc:
                    errors.append(RuntimeError(f"Close failed ({self.db_path.name}, tid={entry.thread_id}): {exc}"))

        if errors:
            raise RuntimeError("; ".join(str(e) for e in errors))
        return closed_count
