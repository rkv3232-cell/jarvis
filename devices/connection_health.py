"""Per-node connection health, heartbeat lag, and reconnect counters."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass
class NodeHealthStats:
    device_id: str
    connected: bool = False
    connect_count: int = 0
    disconnect_count: int = 0
    last_rtt_ms: Optional[float] = None
    last_heartbeat_at: Optional[datetime] = None


class ConnectionHealthMonitor:
    def __init__(self) -> None:
        self._stats: dict[str, NodeHealthStats] = {}

    def _entry(self, device_id: str) -> NodeHealthStats:
        if device_id not in self._stats:
            self._stats[device_id] = NodeHealthStats(device_id=device_id)
        return self._stats[device_id]

    def on_connect(self, device_id: str) -> None:
        st = self._entry(device_id)
        st.connected = True
        st.connect_count += 1
        st.last_heartbeat_at = datetime.now(timezone.utc)

    def on_disconnect(self, device_id: str) -> None:
        st = self._entry(device_id)
        st.connected = False
        st.disconnect_count += 1

    def on_heartbeat(self, device_id: str, *, rtt_ms: Optional[float] = None) -> None:
        st = self._entry(device_id)
        st.last_heartbeat_at = datetime.now(timezone.utc)
        if rtt_ms is not None:
            st.last_rtt_ms = round(float(rtt_ms), 2)

    def snapshot(self) -> dict[str, dict]:
        return {
            did: {
                "connected": st.connected,
                "connect_count": st.connect_count,
                "disconnect_count": st.disconnect_count,
                "last_rtt_ms": st.last_rtt_ms,
                "last_heartbeat_at": st.last_heartbeat_at.isoformat() if st.last_heartbeat_at else None,
            }
            for did, st in self._stats.items()
        }
