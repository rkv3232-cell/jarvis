"""Persistent SQLite idempotency helpers for JARVIS Core.

Guarantees:
- Same authenticated actor + idempotency_key + same payload digest -> returns existing task_id.
- Same actor + idempotency_key + mutated payload digest -> raises IdempotencyConflictError.
- Intentional repeats use a fresh request_id / idempotency_key.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass
from typing import Optional

from core.contracts import IncomingCommand


class IdempotencyConflictError(ValueError):
    """Raised when an idempotency key is reused with a different payload."""


def compute_payload_digest(cmd: IncomingCommand) -> str:
    """Compute canonical SHA-256 digest of a command's semantic payload."""
    payload = {
        "actor_ref": cmd.actor.actor_ref,
        "channel": cmd.actor.channel.value,
        "action": cmd.action.strip().lower(),
        "text": cmd.text.strip(),
        "requested_target": cmd.requested_target.value,
        "target_resource": (cmd.target_resource or "").strip(),
    }
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class IdempotencyRecord:
    actor_ref: str
    idempotency_key: str
    payload_hash: str
    task_id: str
    created_at: str


def lookup_idempotency(
    con: sqlite3.Connection,
    actor_ref: str,
    idempotency_key: str,
    payload_hash: str,
) -> Optional[str]:
    """Return existing task_id if exact match exists; raise on payload mismatch."""
    row = con.execute(
        """
        SELECT task_id, payload_hash
        FROM idempotency_keys
        WHERE actor_ref = ? AND idempotency_key = ?
        """,
        (actor_ref, idempotency_key),
    ).fetchone()
    if row is None:
        return None
    existing_task_id, existing_hash = row[0], row[1]
    if existing_hash != payload_hash:
        raise IdempotencyConflictError(
            f"Idempotency key '{idempotency_key}' already used with a different payload."
        )
    return str(existing_task_id)


def store_idempotency(
    con: sqlite3.Connection,
    actor_ref: str,
    idempotency_key: str,
    payload_hash: str,
    task_id: str,
    created_at: str,
) -> None:
    """Insert an idempotency record inside an active transaction."""
    con.execute(
        """
        INSERT INTO idempotency_keys (actor_ref, idempotency_key, payload_hash, task_id, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (actor_ref, idempotency_key, payload_hash, task_id, created_at),
    )
