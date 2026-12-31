"""Heartbeat freshness evaluator (15s proposed heartbeat, 45s stale threshold)."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Optional

HEARTBEAT_INTERVAL_SEC = 15.0
STALE_THRESHOLD_SEC = 45.0


class ConnectionState(str, Enum):
    ONLINE = "online"
    STALE = "stale"
    OFFLINE = "offline"


def evaluate_connection_state(
    last_heartbeat: Optional[datetime],
    *,
    disconnected: bool = False,
    stale_after_sec: float = STALE_THRESHOLD_SEC,
    now: Optional[datetime] = None,
) -> ConnectionState:
    """Classify a device connection from its last heartbeat timestamp."""
    if disconnected or last_heartbeat is None:
        return ConnectionState.OFFLINE
    current = now or datetime.now(timezone.utc)
    hb = last_heartbeat if last_heartbeat.tzinfo else last_heartbeat.replace(tzinfo=timezone.utc)
    age_sec = (current - hb).total_seconds()
    if age_sec > stale_after_sec:
        return ConnectionState.STALE
    return ConnectionState.ONLINE
