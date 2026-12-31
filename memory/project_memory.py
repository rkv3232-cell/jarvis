"""Project-scoped facts & verified solution references (SQLite + redaction)."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from memory.memory_policy import bound_limit, sanitize_memory_text, validate_scope


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ProjectMemoryStore:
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
                CREATE TABLE IF NOT EXISTS project_facts (
                    actor_ref TEXT NOT NULL,
                    project_id TEXT NOT NULL,
                    fact_key TEXT NOT NULL,
                    fact_value TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'fact',
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (actor_ref, project_id, fact_key)
                );
                """
            )
        finally:
            con.close()

    def upsert(
        self,
        *,
        actor_ref: str,
        project_id: str,
        fact_key: str,
        fact_value: str,
        category: str = "fact",
    ) -> dict[str, Any]:
        actor = validate_scope(actor_ref)
        proj = validate_scope(project_id).lower()
        key = fact_key.strip().lower()
        val = sanitize_memory_text(fact_value, max_chars=1200)
        if not key or not val:
            raise ValueError("fact_key and fact_value must be non-empty.")
        now = _utc_iso()
        con = self._connect()
        try:
            con.execute(
                """
                INSERT INTO project_facts (actor_ref, project_id, fact_key, fact_value, category, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(actor_ref, project_id, fact_key) DO UPDATE SET
                    fact_value = excluded.fact_value,
                    category = excluded.category,
                    updated_at = excluded.updated_at;
                """,
                (actor, proj, key, val, category, now),
            )
            return {
                "project_id": proj,
                "fact_key": key,
                "fact_value": val,
                "category": category,
                "provenance": "memory_project",
                "updated_at": now,
            }
        finally:
            con.close()

    def list_facts(self, *, actor_ref: str, project_id: str, limit: int = 20) -> list[dict[str, Any]]:
        actor = validate_scope(actor_ref)
        proj = validate_scope(project_id).lower()
        con = self._connect()
        try:
            rows = con.execute(
                "SELECT project_id, fact_key, fact_value, category, updated_at FROM project_facts WHERE actor_ref = ? AND project_id = ? ORDER BY updated_at DESC LIMIT ?;",
                (actor, proj, bound_limit(limit)),
            ).fetchall()
            return [{**dict(r), "provenance": "memory_project"} for r in rows]
        finally:
            con.close()

    def delete_fact(self, *, actor_ref: str, project_id: str, fact_key: str) -> bool:
        actor = validate_scope(actor_ref)
        proj = validate_scope(project_id).lower()
        con = self._connect()
        try:
            cur = con.execute(
                "DELETE FROM project_facts WHERE actor_ref = ? AND project_id = ? AND fact_key = ?;",
                (actor, proj, fact_key.strip().lower()),
            )
            return cur.rowcount > 0
        finally:
            con.close()
