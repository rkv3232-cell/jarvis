"""SQLite WAL persistent conversation & message store (actor-scoped)."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from core.sqlite_pool import SQLiteConnectionPool
from memory.memory_policy import bound_limit, sanitize_memory_text, validate_scope


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ConversationStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self._pool = SQLiteConnectionPool(self.db_path)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return self._pool.get()

    def close(self) -> None:
        self._pool.close_all()

    def _init_schema(self) -> None:
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE;")
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    conversation_id TEXT PRIMARY KEY,
                    actor_ref TEXT NOT NULL,
                    title TEXT NOT NULL DEFAULT 'JARVIS Session',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL,
                    actor_ref TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    provenance TEXT NOT NULL DEFAULT 'current_request',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id)
                );
                """
            )
            con.execute("CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages (conversation_id, message_id);")
            con.execute("COMMIT;")
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise

    def ensure_conversation(self, *, actor_ref: str, conversation_id: Optional[str] = None, title: str = "JARVIS Session") -> str:
        actor = validate_scope(actor_ref)
        cid = (conversation_id or f"conv-{uuid.uuid4().hex[:12]}").strip()
        now = _utc_iso()
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE;")
            row = con.execute("SELECT actor_ref FROM conversations WHERE conversation_id = ?;", (cid,)).fetchone()
            if row is not None:
                if row["actor_ref"] != actor:
                    raise PermissionError("Conversation belongs to a different actor.")
                con.execute("UPDATE conversations SET updated_at = ? WHERE conversation_id = ?;", (now, cid))
            else:
                con.execute(
                    "INSERT INTO conversations (conversation_id, actor_ref, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?);",
                    (cid, actor, sanitize_memory_text(title, max_chars=120), now, now),
                )
            con.execute("COMMIT;")
            return cid
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise

    def append_message(
        self,
        *,
        actor_ref: str,
        conversation_id: str,
        role: str,
        content: str,
        provenance: str = "current_request",
    ) -> dict[str, Any]:
        actor = validate_scope(actor_ref)
        self.ensure_conversation(actor_ref=actor, conversation_id=conversation_id)
        safe_content = sanitize_memory_text(content, max_chars=4000)
        now = _utc_iso()
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE;")
            cur = con.execute(
                "INSERT INTO messages (conversation_id, actor_ref, role, content, provenance, created_at) VALUES (?, ?, ?, ?, ?, ?);",
                (conversation_id, actor, role, safe_content, provenance, now),
            )
            con.execute("UPDATE conversations SET updated_at = ? WHERE conversation_id = ?;", (now, conversation_id))
            msg_id = int(cur.lastrowid)
            con.execute("COMMIT;")
            return {
                "message_id": msg_id,
                "conversation_id": conversation_id,
                "role": role,
                "content": safe_content,
                "provenance": provenance,
                "created_at": now,
            }
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise

    def list_conversations(self, *, actor_ref: str, limit: int = 20) -> list[dict[str, Any]]:
        actor = validate_scope(actor_ref)
        con = self._connect()
        rows = con.execute(
            "SELECT conversation_id, title, created_at, updated_at FROM conversations WHERE actor_ref = ? ORDER BY updated_at DESC LIMIT ?;",
            (actor, bound_limit(limit)),
        ).fetchall()
        return [dict(r) for r in rows]

    def rename_conversation(self, *, actor_ref: str, conversation_id: str, title: str) -> Optional[dict[str, Any]]:
        actor = validate_scope(actor_ref)
        safe_title = sanitize_memory_text(title, max_chars=120).strip()
        if not safe_title:
            raise ValueError("Conversation title cannot be empty.")
        now = _utc_iso()
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE;")
            row = con.execute(
                "SELECT actor_ref FROM conversations WHERE conversation_id = ?;",
                (conversation_id,),
            ).fetchone()
            if row is None or row["actor_ref"] != actor:
                con.execute("COMMIT;")
                return None
            con.execute(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE conversation_id = ? AND actor_ref = ?;",
                (safe_title, now, conversation_id, actor),
            )
            updated = con.execute(
                "SELECT conversation_id, title, created_at, updated_at FROM conversations WHERE conversation_id = ?;",
                (conversation_id,),
            ).fetchone()
            con.execute("COMMIT;")
            return dict(updated) if updated else None
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise

    def get_messages(self, *, actor_ref: str, conversation_id: str, limit: int = 20) -> list[dict[str, Any]]:
        actor = validate_scope(actor_ref)
        con = self._connect()
        owner = con.execute("SELECT actor_ref FROM conversations WHERE conversation_id = ?;", (conversation_id,)).fetchone()
        if owner is None or owner["actor_ref"] != actor:
            return []
        rows = con.execute(
            """
            SELECT message_id, role, content, provenance, created_at
            FROM messages
            WHERE conversation_id = ? AND actor_ref = ?
            ORDER BY message_id DESC
            LIMIT ?;
            """,
            (conversation_id, actor, bound_limit(limit)),
        ).fetchall()
        return [dict(r) for r in reversed(rows)]
