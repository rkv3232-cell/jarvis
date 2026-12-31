"""Persistent multi-turn task continuity store (per actor & conversation)."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from memory.memory_policy import validate_scope


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class SessionStore:
    """Remembers last verified task, app, target device, and project for safe follow-ups."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=5.0, isolation_level=None)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode = WAL;")
        con.execute("PRAGMA busy_timeout = 5000;")
        return con

    def _init_schema(self) -> None:
        con = self._connect()
        try:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS session_state (
                    actor_ref TEXT NOT NULL,
                    session_key TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (actor_ref, session_key)
                );
                """
            )
        finally:
            con.close()

    def update(self, *, actor_ref: str, session_key: str = "default", **updates: Any) -> dict[str, Any]:
        actor = validate_scope(actor_ref)
        key = validate_scope(session_key)
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE;")
            row = con.execute(
                "SELECT state_json FROM session_state WHERE actor_ref = ? AND session_key = ?;",
                (actor, key),
            ).fetchone()
            state = json.loads(row["state_json"]) if row else {}
            state.update(updates)
            now = _utc_iso()
            con.execute(
                """
                INSERT INTO session_state (actor_ref, session_key, state_json, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(actor_ref, session_key) DO UPDATE SET
                    state_json = excluded.state_json,
                    updated_at = excluded.updated_at;
                """,
                (actor, key, json.dumps(state, ensure_ascii=False), now),
            )
            con.execute("COMMIT;")
            return state
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise
        finally:
            con.close()

    def get(self, *, actor_ref: str, session_key: str = "default") -> dict[str, Any]:
        actor = validate_scope(actor_ref)
        key = validate_scope(session_key)
        con = self._connect()
        try:
            row = con.execute(
                "SELECT state_json FROM session_state WHERE actor_ref = ? AND session_key = ?;",
                (actor, key),
            ).fetchone()
            return json.loads(row["state_json"]) if row else {}
        finally:
            con.close()
