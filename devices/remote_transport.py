"""Real RemoteTransport bridging CommandOrchestrator <-> authenticated WebSocket device nodes."""

from __future__ import annotations

from typing import Any, Optional

from core.contracts import VerificationEvidence
from devices.command_dispatcher import CommandDispatcher
from devices.device_registry import DeviceRecord
from devices.node_protocol import TaskResponseEnvelope


class WebSocketRemoteTransport:
    """Implements CommandOrchestrator's RemoteTransport protocol cleanly."""

    def __init__(self, dispatcher: CommandDispatcher, *, default_timeout_sec: float = 10.0) -> None:
        self.dispatcher = dispatcher
        self.default_timeout_sec = default_timeout_sec

    def dispatch(
        self,
        *,
        task_id: str,
        device: DeviceRecord,
        action: str,
        params: dict[str, Any],
    ) -> tuple[TaskResponseEnvelope, Optional[VerificationEvidence], str]:
        return self.dispatcher.dispatch_sync(
            task_id=task_id,
            device_id=device.device_id,
            session_id=device.session_id,
            action=action,
            params=params,
            timeout_sec=self.default_timeout_sec,
        )
