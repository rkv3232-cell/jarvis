"""Persistent SQLite-backed device registry for RAJ PC, Laptop, and Mobile nodes."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from core.contracts import TargetDevice
from devices.heartbeat import ConnectionState, STALE_THRESHOLD_SEC, evaluate_connection_state
from devices.node_protocol import DeviceRegisterRequest, HeartbeatRequest


def _utc_iso(dt: Optional[datetime] = None) -> str:
    return (dt or datetime.now(timezone.utc)).astimezone(timezone.utc).isoformat()


def _parse_iso(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


@dataclass
class DeviceRecord:
    device_id: str
    device_class: TargetDevice
    display_name: str
    session_id: str
    capabilities: list[str]
    supported_actions: list[str]
    interactive_desktop: bool
    node_version: str
    last_heartbeat: Optional[datetime]
    disconnected: bool
    telemetry: dict[str, Any]
    stale_after_sec: float = STALE_THRESHOLD_SEC

    def connection_state(self, *, now: Optional[datetime] = None) -> ConnectionState:
        return evaluate_connection_state(
            self.last_heartbeat,
            disconnected=self.disconnected,
            stale_after_sec=self.stale_after_sec,
            now=now,
        )

    def to_dict(self, *, now: Optional[datetime] = None) -> dict[str, Any]:
        return {
            "device_id": self.device_id,
            "device_class": self.device_class.value,
            "display_name": self.display_name,
            "session_id": self.session_id,
            "capabilities": self.capabilities,
            "supported_actions": self.supported_actions,
            "interactive_desktop": self.interactive_desktop,
            "node_version": self.node_version,
            "connection_state": self.connection_state(now=now).value,
            "last_heartbeat": _utc_iso(self.last_heartbeat) if self.last_heartbeat else None,
            "telemetry": self.telemetry,
        }


class DeviceRegistry:
    """Durable SQLite registry for paired devices and heartbeats."""

    def __init__(self, db_path: Path, *, stale_after_sec: float = STALE_THRESHOLD_SEC) -> None:
        self.db_path = Path(db_path)
        self.stale_after_sec = stale_after_sec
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
                CREATE TABLE IF NOT EXISTS devices (
                    device_id TEXT PRIMARY KEY,
                    device_class TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    capabilities_json TEXT NOT NULL DEFAULT '[]',
                    supported_actions_json TEXT NOT NULL DEFAULT '[]',
                    interactive_desktop INTEGER NOT NULL DEFAULT 0,
                    node_version TEXT NOT NULL DEFAULT '0.2.0',
                    last_heartbeat TEXT,
                    disconnected INTEGER NOT NULL DEFAULT 0,
                    telemetry_json TEXT NOT NULL DEFAULT '{}',
                    updated_at TEXT NOT NULL
                );
                """
            )
        finally:
            con.close()

    def _row_to_record(self, row: sqlite3.Row) -> DeviceRecord:
        return DeviceRecord(
            device_id=row["device_id"],
            device_class=TargetDevice(row["device_class"]),
            display_name=row["display_name"],
            session_id=row["session_id"],
            capabilities=json.loads(row["capabilities_json"]),
            supported_actions=json.loads(row["supported_actions_json"]),
            interactive_desktop=bool(row["interactive_desktop"]),
            node_version=row["node_version"],
            last_heartbeat=_parse_iso(row["last_heartbeat"]),
            disconnected=bool(row["disconnected"]),
            telemetry=json.loads(row["telemetry_json"]),
            stale_after_sec=self.stale_after_sec,
        )

    def register(self, req: DeviceRegisterRequest, *, now: Optional[datetime] = None) -> DeviceRecord:
        now_iso = _utc_iso(now)
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE;")
            con.execute(
                """
                INSERT INTO devices (
                    device_id, device_class, display_name, session_id,
                    capabilities_json, supported_actions_json, interactive_desktop,
                    node_version, last_heartbeat, disconnected, telemetry_json, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, '{}', ?)
                ON CONFLICT(device_id) DO UPDATE SET
                    device_class = excluded.device_class,
                    display_name = excluded.display_name,
                    session_id = excluded.session_id,
                    capabilities_json = excluded.capabilities_json,
                    supported_actions_json = excluded.supported_actions_json,
                    interactive_desktop = excluded.interactive_desktop,
                    node_version = excluded.node_version,
                    last_heartbeat = excluded.last_heartbeat,
                    disconnected = 0,
                    updated_at = excluded.updated_at;
                """,
                (
                    req.device_id,
                    req.device_class.value,
                    req.display_name,
                    req.session_id,
                    json.dumps(sorted(set(req.capabilities))),
                    json.dumps(sorted(set(req.supported_actions))),
                    int(req.interactive_desktop),
                    req.node_version,
                    now_iso,
                    now_iso,
                ),
            )
            row = con.execute("SELECT * FROM devices WHERE device_id = ?;", (req.device_id,)).fetchone()
            con.execute("COMMIT;")
            return self._row_to_record(row)
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise
        finally:
            con.close()

    def record_heartbeat(self, hb: HeartbeatRequest, *, now: Optional[datetime] = None) -> tuple[bool, str, Optional[DeviceRecord]]:
        """Update heartbeat only if device_id and active session_id match."""
        now_dt = now or datetime.now(timezone.utc)
        now_iso = _utc_iso(now_dt)
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE;")
            row = con.execute("SELECT * FROM devices WHERE device_id = ?;", (hb.device_id,)).fetchone()
            if row is None:
                con.execute("COMMIT;")
                return False, "DEVICE_NOT_REGISTERED", None
            if row["session_id"] != hb.session_id:
                con.execute("COMMIT;")
                return False, "SESSION_ID_MISMATCH", self._row_to_record(row)
            telemetry_json = (
                json.dumps(hb.telemetry.model_dump(mode="json"))
                if hb.telemetry is not None
                else row["telemetry_json"]
            )
            con.execute(
                """
                UPDATE devices
                SET last_heartbeat = ?, disconnected = 0,
                    interactive_desktop = ?, telemetry_json = ?, updated_at = ?
                WHERE device_id = ?;
                """,
                (now_iso, int(hb.interactive_desktop), telemetry_json, now_iso, hb.device_id),
            )
            updated = con.execute("SELECT * FROM devices WHERE device_id = ?;", (hb.device_id,)).fetchone()
            con.execute("COMMIT;")
            return True, "OK", self._row_to_record(updated)
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK;")
            raise
        finally:
            con.close()

    def mark_offline(self, device_id: str, *, now: Optional[datetime] = None) -> None:
        con = self._connect()
        try:
            con.execute(
                "UPDATE devices SET disconnected = 1, updated_at = ? WHERE device_id = ?;",
                (_utc_iso(now), device_id),
            )
        finally:
            con.close()

    def get(self, device_id: str) -> Optional[DeviceRecord]:
        con = self._connect()
        try:
            row = con.execute("SELECT * FROM devices WHERE device_id = ?;", (device_id,)).fetchone()
            return self._row_to_record(row) if row else None
        finally:
            con.close()

    def list_devices(self) -> list[DeviceRecord]:
        con = self._connect()
        try:
            rows = con.execute("SELECT * FROM devices ORDER BY device_class, device_id;").fetchall()
            return [self._row_to_record(r) for r in rows]
        finally:
            con.close()
