"""Lightweight persistent SQLite proactive scheduler (zero heavy external deps).

Supports:
- One-time & recurring reminders (timezone-aware, default Asia/Kolkata)
- Edit, cancel, expiry, missed-job policy ('skip' | 'fire_once')
- Duplicate fire prevention via atomic last_fired_key
- Restart recovery
- Quiet hours (defers non-critical notifications)
- Repeated-alert deduplication
- Pluggable notification sink (fake sink for isolated tests)
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Optional
from zoneinfo import ZoneInfo

from core.policy_engine import redact_secrets
from core.sqlite_pool import SQLiteConnectionPool


def _utc_iso(dt: Optional[datetime] = None) -> str:
    return (dt or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()


def _parse_iso(val: Optional[str]) -> Optional[datetime]:
    if not val:
        return None
    dt = datetime.fromisoformat(val)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class ProactiveScheduler:
    def __init__(
        self,
        db_path: Path,
        *,
        sink: Optional[Callable[[dict[str, Any]], None]] = None,
        quiet_hours: Optional[tuple[int, int]] = None,  # (start_hour, end_hour) local
        default_tz: str = "Asia/Kolkata",
    ) -> None:
        self.db_path = Path(db_path)
        self._pool = SQLiteConnectionPool(self.db_path)
        self.sink = sink
        self.quiet_hours = quiet_hours
        self.default_tz = default_tz
        self._init_schema()

    def close(self) -> None:
        self._pool.close_all()

    def _init_schema(self) -> None:
        con = self._pool.get()
        con.execute("BEGIN IMMEDIATE;")
        try:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS reminders (
                    reminder_id TEXT PRIMARY KEY,
                    actor_ref TEXT NOT NULL,
                    title TEXT NOT NULL,
                    due_at TEXT NOT NULL,
                    timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata',
                    recurrence_sec INTEGER,
                    missed_policy TEXT NOT NULL DEFAULT 'fire_once',
                    priority TEXT NOT NULL DEFAULT 'normal',
                    expires_at TEXT,
                    dedup_key TEXT,
                    status TEXT NOT NULL DEFAULT 'scheduled',
                    last_fired_key TEXT,
                    fire_count INTEGER NOT NULL DEFAULT 0,
                    retry_count INTEGER NOT NULL DEFAULT 0,
                    last_delivery_status TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            cols = {r["name"] for r in con.execute("PRAGMA table_info(reminders);").fetchall()}
            if "retry_count" not in cols:
                con.execute("ALTER TABLE reminders ADD COLUMN retry_count INTEGER NOT NULL DEFAULT 0;")
            if "last_delivery_status" not in cols:
                con.execute("ALTER TABLE reminders ADD COLUMN last_delivery_status TEXT;")
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS alert_dedup (
                    dedup_key TEXT PRIMARY KEY,
                    last_sent_at TEXT NOT NULL
                );
                """
            )
            con.execute("COMMIT;")
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise

    def _in_quiet_hours(self, tz_name: str, now: datetime) -> bool:
        if self.quiet_hours is None:
            return False
        try:
            local_hour = now.astimezone(ZoneInfo(tz_name)).hour
        except Exception:
            local_hour = now.hour
        start, end = self.quiet_hours
        if start <= end:
            return start <= local_hour < end
        return local_hour >= start or local_hour < end

    def create_reminder(
        self,
        *,
        actor_ref: str,
        title: str,
        due_at: datetime,
        tz_name: Optional[str] = None,
        recurrence_sec: Optional[int] = None,
        missed_policy: str = "fire_once",
        priority: str = "normal",
        expires_at: Optional[datetime] = None,
        dedup_key: Optional[str] = None,
    ) -> dict[str, Any]:
        safe_title = redact_secrets((title or "").strip())
        if not safe_title:
            raise ValueError("Reminder title cannot be empty.")
        rid = f"rem-{uuid.uuid4().hex[:10]}"
        now_iso = _utc_iso()
        due_iso = _utc_iso(due_at)
        exp_iso = _utc_iso(expires_at) if expires_at else None
        tz = tz_name or self.default_tz
        con = self._pool.get()
        con.execute("BEGIN IMMEDIATE;")
        try:
            con.execute(
                """
                INSERT INTO reminders (
                    reminder_id, actor_ref, title, due_at, timezone, recurrence_sec,
                    missed_policy, priority, expires_at, dedup_key, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'scheduled', ?, ?);
                """,
                (rid, actor_ref, safe_title[:240], due_iso, tz, recurrence_sec, missed_policy, priority, exp_iso, dedup_key, now_iso, now_iso),
            )
            con.execute("COMMIT;")
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise
        return self.get_reminder(rid, actor_ref=actor_ref) or {}

    def edit_reminder(self, reminder_id: str, *, actor_ref: str, title: Optional[str] = None, due_at: Optional[datetime] = None) -> Optional[dict[str, Any]]:
        con = self._pool.get()
        row = con.execute("SELECT * FROM reminders WHERE reminder_id = ? AND actor_ref = ?;", (reminder_id, actor_ref)).fetchone()
        if row is None or row["status"] == "cancelled":
            return None
        new_title = redact_secrets(title.strip())[:240] if title else row["title"]
        new_due = _utc_iso(due_at) if due_at else row["due_at"]
        con.execute("BEGIN IMMEDIATE;")
        con.execute(
            "UPDATE reminders SET title = ?, due_at = ?, updated_at = ? WHERE reminder_id = ?;",
            (new_title, new_due, _utc_iso(), reminder_id),
        )
        con.execute("COMMIT;")
        return self.get_reminder(reminder_id, actor_ref=actor_ref)

    def cancel_reminder(self, reminder_id: str, *, actor_ref: str) -> bool:
        con = self._pool.get()
        cur = con.execute(
            "UPDATE reminders SET status = 'cancelled', updated_at = ? WHERE reminder_id = ? AND actor_ref = ? AND status != 'cancelled';",
            (_utc_iso(), reminder_id, actor_ref),
        )
        return cur.rowcount > 0

    def get_reminder(self, reminder_id: str, *, actor_ref: str) -> Optional[dict[str, Any]]:
        con = self._pool.get()
        row = con.execute("SELECT * FROM reminders WHERE reminder_id = ? AND actor_ref = ?;", (reminder_id, actor_ref)).fetchone()
        return dict(row) if row else None

    def list_reminders(self, *, actor_ref: str, include_cancelled: bool = False) -> list[dict[str, Any]]:
        con = self._pool.get()
        if include_cancelled:
            rows = con.execute("SELECT * FROM reminders WHERE actor_ref = ? ORDER BY due_at ASC;", (actor_ref,)).fetchall()
        else:
            rows = con.execute("SELECT * FROM reminders WHERE actor_ref = ? AND status != 'cancelled' ORDER BY due_at ASC;", (actor_ref,)).fetchall()
        return [dict(r) for r in rows]

    def should_send_alert(self, dedup_key: str, *, cooldown_sec: int = 300, now: Optional[datetime] = None) -> bool:
        """Deduplicate repeated service-health alerts."""
        current = now or datetime.now(timezone.utc)
        con = self._pool.get()
        row = con.execute("SELECT last_sent_at FROM alert_dedup WHERE dedup_key = ?;", (dedup_key,)).fetchone()
        if row is not None:
            last_dt = _parse_iso(row["last_sent_at"])
            if last_dt is not None and (current - last_dt).total_seconds() < cooldown_sec:
                return False
        con.execute(
            """
            INSERT INTO alert_dedup (dedup_key, last_sent_at) VALUES (?, ?)
            ON CONFLICT(dedup_key) DO UPDATE SET last_sent_at = excluded.last_sent_at;
            """,
            (dedup_key, _utc_iso(current)),
        )
        return True

    def run_due(self, *, now: Optional[datetime] = None) -> dict[str, list[str]]:
        """Process due reminders safely with expiration, missed-job policy, quiet hours, and dedup."""
        current = now or datetime.now(timezone.utc)
        now_iso = _utc_iso(current)
        fired: list[str] = []
        expired: list[str] = []
        deferred_quiet: list[str] = []
        skipped_missed: list[str] = []

        con = self._pool.get()
        rows = con.execute("SELECT * FROM reminders WHERE status = 'scheduled';").fetchall()
        for row in rows:
            rid = row["reminder_id"]
            exp_dt = _parse_iso(row["expires_at"])
            if exp_dt is not None and current >= exp_dt:
                con.execute("UPDATE reminders SET status = 'expired', updated_at = ? WHERE reminder_id = ?;", (now_iso, rid))
                expired.append(rid)
                continue

            due_dt = _parse_iso(row["due_at"])
            if due_dt is None or current < due_dt:
                continue

            # Missed job policy (> 5 min late)
            if (current - due_dt).total_seconds() > 300 and row["missed_policy"] == "skip":
                if row["recurrence_sec"]:
                    next_due = current + timedelta(seconds=int(row["recurrence_sec"]))
                    con.execute("UPDATE reminders SET due_at = ?, updated_at = ? WHERE reminder_id = ?;", (_utc_iso(next_due), now_iso, rid))
                else:
                    con.execute("UPDATE reminders SET status = 'skipped_missed', updated_at = ? WHERE reminder_id = ?;", (now_iso, rid))
                skipped_missed.append(rid)
                continue

            # Quiet hours defer non-critical notifications
            if row["priority"] != "critical" and self._in_quiet_hours(row["timezone"], current):
                deferred_quiet.append(rid)
                continue

            fire_key = f"{rid}:{row['due_at']}"
            if row["last_fired_key"] == fire_key:
                continue  # Duplicate fire prevention

            # Atomic claim: prevents double firing across concurrent workers
            con.execute("BEGIN IMMEDIATE;")
            try:
                cur = con.execute(
                    """
                    UPDATE reminders
                    SET status = 'firing', updated_at = ?
                    WHERE reminder_id = ? AND status = 'scheduled'
                      AND (last_fired_key IS NULL OR last_fired_key != ?);
                    """,
                    (now_iso, rid, fire_key),
                )
                claimed = cur.rowcount == 1
                con.execute("COMMIT;")
            except Exception:
                if con.in_transaction:
                    con.execute("ROLLBACK;")
                raise
            if not claimed:
                continue

            # Fire through pluggable notification sink (never sends externally during tests)
            event = {
                "reminder_id": rid,
                "actor_ref": row["actor_ref"],
                "title": row["title"],
                "priority": row["priority"],
                "due_at": row["due_at"],
                "fired_at": now_iso,
            }
            delivery_status = "delivered_sink" if self.sink is not None else "no_sink_recorded"
            sink_ok = True
            if self.sink is not None:
                try:
                    self.sink(event)
                except Exception as exc:
                    sink_ok = False
                    delivery_status = f"failed:{type(exc).__name__}"

            con.execute("BEGIN IMMEDIATE;")
            try:
                if not sink_ok:
                    retries = int(row["retry_count"] or 0) + 1
                    next_status = "failed" if retries >= 3 else "scheduled"
                    con.execute(
                        """
                        UPDATE reminders
                        SET status = ?, retry_count = ?, last_delivery_status = ?, updated_at = ?
                        WHERE reminder_id = ?;
                        """,
                        (next_status, retries, delivery_status[:120], now_iso, rid),
                    )
                elif row["recurrence_sec"]:
                    next_due = due_dt + timedelta(seconds=int(row["recurrence_sec"]))
                    if next_due <= current:
                        next_due = current + timedelta(seconds=int(row["recurrence_sec"]))
                    con.execute(
                        """
                        UPDATE reminders
                        SET status = 'scheduled', due_at = ?, last_fired_key = ?,
                            fire_count = fire_count + 1, retry_count = 0,
                            last_delivery_status = ?, updated_at = ?
                        WHERE reminder_id = ?;
                        """,
                        (_utc_iso(next_due), fire_key, delivery_status[:120], now_iso, rid),
                    )
                else:
                    con.execute(
                        """
                        UPDATE reminders
                        SET status = 'fired', last_fired_key = ?,
                            fire_count = fire_count + 1, retry_count = 0,
                            last_delivery_status = ?, updated_at = ?
                        WHERE reminder_id = ?;
                        """,
                        (fire_key, delivery_status[:120], now_iso, rid),
                    )
                con.execute("COMMIT;")
            except Exception:
                if con.in_transaction:
                    con.execute("ROLLBACK;")
                raise
            if sink_ok:
                fired.append(rid)

        return {
            "fired": fired,
            "expired": expired,
            "deferred_quiet": deferred_quiet,
            "skipped_missed": skipped_missed,
        }
