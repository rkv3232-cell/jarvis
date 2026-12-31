"""Explicit user preference store (UPSERT prevents contradictory duplicates)."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from memory.memory_policy import sanitize_memory_text, validate_scope


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class PreferenceStore:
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
                CREATE TABLE IF NOT EXISTS user_preferences (
                    actor_ref TEXT NOT NULL,
                    pref_key TEXT NOT NULL,
                    pref_value TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (actor_ref, pref_key)
                );
                """
            )
        finally:
            con.close()

    def set_preference(self, *, actor_ref: str, pref_key: str, pref_value: str) -> dict[str, Any]:
        actor = validate_scope(actor_ref)
        key = pref_key.strip().lower()
        val = sanitize_memory_text(pref_value, max_chars=400)
        if not key or not val:
            raise ValueError("pref_key and pref_value must be non-empty.")
        now = _utc_iso()
        con = self._connect()
        try:
            con.execute(
                """
                INSERT INTO user_preferences (actor_ref, pref_key, pref_value, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(actor_ref, pref_key) DO UPDATE SET
                    pref_value = excluded.pref_value,
                    updated_at = excluded.updated_at;
                """,
                (actor, key, val, now),
            )
            return {
                "actor_ref": actor,
                "pref_key": key,
                "pref_value": val,
                "provenance": "memory_preference",
                "updated_at": now,
            }
        finally:
            con.close()

    def get_preference(self, *, actor_ref: str, pref_key: str) -> Optional[dict[str, Any]]:
        actor = validate_scope(actor_ref)
        con = self._connect()
        try:
            row = con.execute(
                "SELECT pref_key, pref_value, updated_at FROM user_preferences WHERE actor_ref = ? AND pref_key = ?;",
                (actor, pref_key.strip().lower()),
            ).fetchone()
            if row is None:
                return None
            return {
                "pref_key": row["pref_key"],
                "pref_value": row["pref_value"],
                "provenance": "memory_preference",
                "updated_at": row["updated_at"],
            }
        finally:
            con.close()

    def list_preferences(self, *, actor_ref: str) -> list[dict[str, Any]]:
        actor = validate_scope(actor_ref)
        con = self._connect()
        try:
            rows = con.execute(
                "SELECT pref_key, pref_value, updated_at FROM user_preferences WHERE actor_ref = ? ORDER BY pref_key;",
                (actor,),
            ).fetchall()
            return [
                {
                    "pref_key": r["pref_key"],
                    "pref_value": r["pref_value"],
                    "provenance": "memory_preference",
                    "updated_at": r["updated_at"],
                }
                for r in rows
            ]
        finally:
            con.close()

    def delete_preference(self, *, actor_ref: str, pref_key: str) -> bool:
        actor = validate_scope(actor_ref)
        con = self._connect()
        try:
            cur = con.execute(
                "DELETE FROM user_preferences WHERE actor_ref = ? AND pref_key = ?;",
                (actor, pref_key.strip().lower()),
            )
            return cur.rowcount > 0
        finally:
            con.close()
