"""Persistent SQLite Telegram update deduplication & offset storage (single-receiver safe)."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class TelegramOffsetStore:
    """Persists last update_id offset and deduplicates repeated update deliveries across restarts."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=5.0, isolation_level=None)
        con.execute("PRAGMA journal_mode = WAL;")
        con.execute("PRAGMA busy_timeout = 5000;")
        return con

    def _init_schema(self) -> None:
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE;")
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS processed_updates (
                    update_id INTEGER PRIMARY KEY,
                    processed_at TEXT NOT NULL
                );
                """
            )
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS receiver_state (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            con.execute("COMMIT;")
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise
        finally:
            con.close()

    def claim_update(self, update_id: int) -> bool:
        """Atomically record update_id. Returns True if new, False if duplicate."""
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE;")
            row = con.execute("SELECT 1 FROM processed_updates WHERE update_id = ?;", (int(update_id),)).fetchone()
            if row is not None:
                con.execute("COMMIT;")
                return False
            now = _utc_iso()
            con.execute("INSERT INTO processed_updates (update_id, processed_at) VALUES (?, ?);", (int(update_id), now))
            cur_off = self.get_last_offset_in_tx(con)
            if int(update_id) >= cur_off:
                con.execute(
                    """
                    INSERT INTO receiver_state (key, value, updated_at) VALUES ('last_offset', ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at;
                    """,
                    (str(int(update_id) + 1), now),
                )
            con.execute("COMMIT;")
            return True
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise
        finally:
            con.close()

    def get_last_offset_in_tx(self, con: sqlite3.Connection) -> int:
        row = con.execute("SELECT value FROM receiver_state WHERE key = 'last_offset';").fetchone()
        return int(row[0]) if row else 0

    def get_last_offset(self) -> int:
        con = self._connect()
        try:
            return self.get_last_offset_in_tx(con)
        finally:
            con.close()
