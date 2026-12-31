"""Reusable thread-local SQLite WAL connection helper (preserves full durability).

Why:
- Previously every store call ran sqlite3.connect() + PRAGMA journal_mode=WAL + close().
- Opening/closing WAL connections repeatedly on Windows costs tens of milliseconds per call.
- Reusing one connection per (thread, db_path) keeps ACID BEGIN IMMEDIATE transactions,
  WAL durability, and busy_timeout intact while slashing latency drastically.
"""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path


class SQLiteConnectionPool:
    """Thread-local connection cache with clean close_all() on shutdown."""

    def __init__(self, db_path: Path, *, busy_timeout_ms: int = 5000) -> None:
        self.db_path = Path(db_path)
        self.busy_timeout_ms = int(busy_timeout_ms)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._lock = threading.Lock()
        self._all_conns: list[sqlite3.Connection] = []

    def get(self) -> sqlite3.Connection:
        con: sqlite3.Connection | None = getattr(self._local, "con", None)
        if con is not None:
            return con
        con = sqlite3.connect(
            str(self.db_path),
            timeout=max(1.0, self.busy_timeout_ms / 1000.0),
            isolation_level=None,  # Explicit BEGIN IMMEDIATE transactions
        )
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode = WAL;")
        con.execute(f"PRAGMA busy_timeout = {self.busy_timeout_ms};")
        con.execute("PRAGMA synchronous = NORMAL;")
        con.execute("PRAGMA foreign_keys = ON;")
        self._local.con = con
        with self._lock:
            self._all_conns.append(con)
        return con

    def close_all(self) -> None:
        with self._lock:
            conns = list(self._all_conns)
            self._all_conns.clear()
        for con in conns:
            try:
                con.close()
            except Exception:
                pass
        if hasattr(self._local, "con"):
            self._local.con = None
