"""Application-owned SQLite FTS5 memory store (strictly separate from backup DBs).

Supports:
- Scoped memory writes (never touches JARVIS_IMPORTANT_BACKUP databases).
- Read after connection close and separate-process restart.
- Bounded parameterized FTS5 search.
- Automatic secret/PII redaction on write AND read.
"""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from core.policy_engine import redact_secrets


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_fts_expr(query: str) -> str:
    tokens = [tok.replace('"', " ").strip() for tok in query.split()]
    cleaned = [t for t in tokens if t]
    return " AND ".join(f'"{t}"' for t in cleaned[:10])


class AppMemoryStore:
    """Durable, owner-scoped memory store for the new JARVIS Core."""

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
            con.execute("BEGIN IMMEDIATE;")
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    memory_id TEXT PRIMARY KEY,
                    scope TEXT NOT NULL,
                    key TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            con.execute(
                """
                CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(
                    memory_id UNINDEXED,
                    scope UNINDEXED,
                    key,
                    content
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

    def write(self, *, scope: str, key: str, content: str) -> dict[str, Any]:
        """Store a scoped fact with mandatory secret redaction."""
        norm_scope = (scope or "").strip()
        norm_key = (key or "").strip()
        norm_content = redact_secrets((content or "").strip())
        if not norm_scope or not norm_key or not norm_content:
            raise ValueError("scope, key, and content must be non-empty.")

        memory_id = f"mem-{uuid.uuid4().hex[:12]}"
        created_at = _utc_iso()
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE;")
            con.execute(
                "INSERT INTO memories (memory_id, scope, key, content, created_at) VALUES (?, ?, ?, ?, ?);",
                (memory_id, norm_scope, norm_key, norm_content, created_at),
            )
            con.execute(
                "INSERT INTO memories_fts (memory_id, scope, key, content) VALUES (?, ?, ?, ?);",
                (memory_id, norm_scope, norm_key, norm_content),
            )
            con.execute("COMMIT;")
            return {
                "memory_id": memory_id,
                "scope": norm_scope,
                "key": norm_key,
                "content": norm_content,
                "created_at": created_at,
            }
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise
        finally:
            con.close()

    def get(self, memory_id: str, *, scope: str) -> Optional[dict[str, Any]]:
        con = self._connect()
        try:
            row = con.execute(
                "SELECT memory_id, scope, key, content, created_at FROM memories WHERE memory_id = ? AND scope = ?;",
                (memory_id, scope.strip()),
            ).fetchone()
            if row is None:
                return None
            return {
                "memory_id": row["memory_id"],
                "scope": row["scope"],
                "key": row["key"],
                "content": redact_secrets(row["content"]),
                "created_at": row["created_at"],
            }
        finally:
            con.close()

    def search(self, query: str, *, scope: str, limit: int = 10) -> list[dict[str, Any]]:
        expr = _safe_fts_expr(query or "")
        if not expr:
            return []
        bounded = max(1, min(int(limit), 25))
        con = self._connect()
        try:
            rows = con.execute(
                """
                SELECT m.memory_id, m.scope, m.key, m.content, m.created_at
                FROM memories_fts f
                JOIN memories m ON m.memory_id = f.memory_id
                WHERE memories_fts MATCH ? AND m.scope = ?
                LIMIT ?;
                """,
                (expr, scope.strip(), bounded),
            ).fetchall()
            return [
                {
                    "memory_id": r["memory_id"],
                    "scope": r["scope"],
                    "key": r["key"],
                    "content": redact_secrets(r["content"]),
                    "created_at": r["created_at"],
                }
                for r in rows
            ]
        finally:
            con.close()
