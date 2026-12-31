"""SQLite-backed cross-process Telegram receiver status & heartbeat store.

Never stores bot tokens, URLs with tokens, or private message content.
Distinguishes: disabled, configured, starting, connected, polling,
disconnected, conflicted, failed, and stale.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Optional

from core.sqlite_pool import SQLiteConnectionPool


class ReceiverLifecycleState(str, Enum):
    DISABLED = "disabled"
    CONFIGURED = "configured"
    STARTING = "starting"
    CONNECTED = "connected"
    POLLING = "polling"
    DISCONNECTED = "disconnected"
    CONFLICTED = "conflicted"
    FAILED = "failed"
    STALE = "stale"


def _utc_iso(dt: Optional[datetime] = None) -> str:
    return (dt or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()


def _parse_iso(val: Optional[str]) -> Optional[datetime]:
    if not val:
        return None
    dt = datetime.fromisoformat(val)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class TelegramStatusStore:
    def __init__(self, db_path: Path, *, stale_after_sec: float = 45.0) -> None:
        self.db_path = Path(db_path)
        self.stale_after_sec = float(stale_after_sec)
        self._pool = SQLiteConnectionPool(self.db_path)
        self._init_schema()

    def close(self) -> None:
        self._pool.close_all()

    def _init_schema(self) -> None:
        con = self._pool.get()
        con.execute(
            """
            CREATE TABLE IF NOT EXISTS receiver_health (
                receiver_id TEXT PRIMARY KEY,
                state TEXT NOT NULL,
                pid INTEGER,
                last_heartbeat_at TEXT,
                last_successful_poll_at TEXT,
                last_error_code TEXT,
                updates_processed INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );
            """
        )

    def update(
        self,
        *,
        state: ReceiverLifecycleState,
        receiver_id: str = "primary",
        last_successful_poll_at: Optional[datetime] = None,
        last_error_code: Optional[str] = None,
        updates_processed: int = 0,
        now: Optional[datetime] = None,
    ) -> None:
        current = now or datetime.now(timezone.utc)
        now_iso = _utc_iso(current)
        con = self._pool.get()
        existing = con.execute(
            "SELECT last_successful_poll_at FROM receiver_health WHERE receiver_id = ?;",
            (receiver_id,),
        ).fetchone()
        poll_iso = (
            _utc_iso(last_successful_poll_at)
            if last_successful_poll_at is not None
            else (existing["last_successful_poll_at"] if existing else None)
        )
        con.execute("BEGIN IMMEDIATE;")
        try:
            con.execute(
                """
                INSERT INTO receiver_health (
                    receiver_id, state, pid, last_heartbeat_at,
                    last_successful_poll_at, last_error_code, updates_processed, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(receiver_id) DO UPDATE SET
                    state = excluded.state,
                    pid = excluded.pid,
                    last_heartbeat_at = excluded.last_heartbeat_at,
                    last_successful_poll_at = excluded.last_successful_poll_at,
                    last_error_code = excluded.last_error_code,
                    updates_processed = excluded.updates_processed,
                    updated_at = excluded.updated_at;
                """,
                (
                    receiver_id,
                    state.value,
                    os.getpid(),
                    now_iso,
                    poll_iso,
                    last_error_code,
                    int(updates_processed),
                    now_iso,
                ),
            )
            con.execute("COMMIT;")
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise

    def snapshot(
        self,
        *,
        token_configured: bool,
        allowlist_configured: bool,
        receiver_id: str = "primary",
        now: Optional[datetime] = None,
    ) -> dict[str, Any]:
        current = now or datetime.now(timezone.utc)
        con = self._pool.get()
        row = con.execute("SELECT * FROM receiver_health WHERE receiver_id = ?;", (receiver_id,)).fetchone()

        if row is None:
            state = (
                ReceiverLifecycleState.CONFIGURED
                if (token_configured and allowlist_configured)
                else ReceiverLifecycleState.DISABLED
            )
            return {
                "state": state.value,
                "polling_active": False,
                "pid": None,
                "last_poll_age_sec": None,
                "last_error_code": None,
                "updates_processed": 0,
            }

        raw_state = ReceiverLifecycleState(row["state"])
        hb_dt = _parse_iso(row["last_heartbeat_at"])
        poll_dt = _parse_iso(row["last_successful_poll_at"])
        poll_age = round(max(0.0, (current - poll_dt).total_seconds()), 2) if poll_dt else None

        active_states = {
            ReceiverLifecycleState.STARTING,
            ReceiverLifecycleState.CONNECTED,
            ReceiverLifecycleState.POLLING,
        }
        effective_state = raw_state
        if raw_state in active_states and hb_dt is not None:
            if (current - hb_dt).total_seconds() > self.stale_after_sec:
                effective_state = ReceiverLifecycleState.STALE

        return {
            "state": effective_state.value,
            "polling_active": (effective_state == ReceiverLifecycleState.POLLING),
            "pid": row["pid"],
            "last_poll_age_sec": poll_age,
            "last_error_code": row["last_error_code"],
            "updates_processed": int(row["updates_processed"]),
        }
