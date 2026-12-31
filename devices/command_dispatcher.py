"""Thread-safe authenticated WebSocket command dispatcher connecting Core <-> Device Nodes."""

from __future__ import annotations

import asyncio
import threading
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import WebSocket

from core.contracts import VerificationEvidence
from devices.connection_health import ConnectionHealthMonitor
from devices.node_protocol import TaskResponseEnvelope


class ConnectedNodeSocket:
    def __init__(self, *, device_id: str, session_id: str, ws: WebSocket, loop: asyncio.AbstractEventLoop) -> None:
        self.device_id = device_id
        self.session_id = session_id
        self.ws = ws
        self.loop = loop


class CommandDispatcher:
    """Routes commands strictly to matching (device_id, session_id) live WebSocket nodes."""

    def __init__(self, health: Optional[ConnectionHealthMonitor] = None) -> None:
        self._lock = threading.Lock()
        self._nodes: dict[str, ConnectedNodeSocket] = {}
        self._pending: dict[str, tuple[str, str, asyncio.Future]] = {}
        self.health = health or ConnectionHealthMonitor()

    def register_socket(self, *, device_id: str, session_id: str, ws: WebSocket, loop: asyncio.AbstractEventLoop) -> None:
        with self._lock:
            self._nodes[device_id] = ConnectedNodeSocket(device_id=device_id, session_id=session_id, ws=ws, loop=loop)
        self.health.on_connect(device_id)

    def unregister_socket(self, *, device_id: str, ws: WebSocket) -> None:
        orphaned: list[tuple[asyncio.AbstractEventLoop, asyncio.Future]] = []
        with self._lock:
            cur = self._nodes.get(device_id)
            if cur is not None and cur.ws is ws:
                del self._nodes[device_id]
                self.health.on_disconnect(device_id)
            for tid, (did, _sid, fut) in list(self._pending.items()):
                if did == device_id:
                    self._pending.pop(tid, None)
                    node_loop = cur.loop if cur else None
                    if node_loop is not None:
                        orphaned.append((node_loop, fut))
        for loop, fut in orphaned:
            if not loop.is_closed():
                loop.call_soon_threadsafe(
                    lambda f=fut: f.set_result(
                        {
                            "ok": False,
                            "error_code": "NODE_DISCONNECTED",
                            "result": {},
                            "evidence": None,
                            "reply": "Sir, remote node execution ke dauran disconnect ho gaya.",
                        }
                    )
                    if not f.done()
                    else None
                )

    def is_connected(self, device_id: str, session_id: Optional[str] = None) -> bool:
        with self._lock:
            node = self._nodes.get(device_id)
            if node is None:
                return False
            if session_id is not None and node.session_id != session_id:
                return False
            return True

    def resolve_response(self, msg: dict[str, Any], *, from_device_id: str, from_session_id: str) -> tuple[bool, str]:
        """Validate correlation before completing a pending future."""
        tid = str(msg.get("task_id", "")).strip()
        if not tid:
            return False, "MISSING_TASK_ID"
        with self._lock:
            entry = self._pending.get(tid)
            if entry is None:
                return False, "UNKNOWN_OR_EXPIRED_TASK_ID"
            exp_dev, exp_sess, fut = entry
            if msg.get("device_id") != exp_dev or from_device_id != exp_dev:
                return False, "DEVICE_ID_MISMATCH"
            if msg.get("session_id") != exp_sess or from_session_id != exp_sess:
                return False, "SESSION_ID_MISMATCH"
            self._pending.pop(tid, None)
        if not fut.done():
            fut.set_result(msg)
        return True, "OK"

    def send_cancel(self, *, task_id: str, device_id: str) -> bool:
        with self._lock:
            node = self._nodes.get(device_id)
            entry = self._pending.pop(task_id, None)
        if node is None:
            return False
        payload = {"type": "cancel_task", "task_id": task_id, "device_id": device_id, "session_id": node.session_id}
        if not node.loop.is_closed():
            asyncio.run_coroutine_threadsafe(node.ws.send_json(payload), node.loop)
        if entry is not None:
            _, _, fut = entry
            if not fut.done() and not node.loop.is_closed():
                node.loop.call_soon_threadsafe(
                    lambda: fut.set_result(
                        {
                            "task_id": task_id,
                            "device_id": device_id,
                            "session_id": node.session_id,
                            "ok": False,
                            "error_code": "CANCELLED_BY_USER",
                            "result": {},
                            "evidence": None,
                            "reply": "Sir, remote task cancel signal bhej diya gaya.",
                        }
                    )
                    if not fut.done()
                    else None
                )
        return True

    def dispatch_sync(
        self,
        *,
        task_id: str,
        device_id: str,
        session_id: str,
        action: str,
        params: dict[str, Any],
        timeout_sec: float = 10.0,
    ) -> tuple[TaskResponseEnvelope, Optional[VerificationEvidence], str]:
        """Dispatch from orchestrator worker thread to live async node socket with deadline."""
        with self._lock:
            node = self._nodes.get(device_id)
        if node is None:
            env = TaskResponseEnvelope(
                task_id=task_id,
                device_id=device_id,
                session_id=session_id,
                ok=False,
                error_code="NODE_NOT_CONNECTED",
            )
            return env, None, f"Sir, device '{device_id}' ka active WebSocket connection nahi hai."

        if node.session_id != session_id:
            env = TaskResponseEnvelope(
                task_id=task_id,
                device_id=device_id,
                session_id=node.session_id,
                ok=False,
                error_code="STALE_SESSION",
            )
            return env, None, "Sir, device session mismatch / stale hai."

        fut: asyncio.Future = node.loop.create_future()
        with self._lock:
            self._pending[task_id] = (device_id, session_id, fut)

        payload = {
            "type": "dispatch_task",
            "task_id": task_id,
            "device_id": device_id,
            "session_id": session_id,
            "action": action,
            "params": params,
            "deadline_sec": timeout_sec,
        }

        async def _send_and_wait():
            await node.ws.send_json(payload)
            return await asyncio.wait_for(fut, timeout=timeout_sec)

        try:
            cf = asyncio.run_coroutine_threadsafe(_send_and_wait(), node.loop)
            raw = cf.result(timeout=timeout_sec + 1.0)
        except Exception:
            with self._lock:
                self._pending.pop(task_id, None)
            env = TaskResponseEnvelope(
                task_id=task_id,
                device_id=device_id,
                session_id=session_id,
                ok=False,
                error_code="REMOTE_TIMEOUT",
            )
            return env, None, "Sir, remote node se response time par nahi mila."

        env = TaskResponseEnvelope(
            task_id=str(raw.get("task_id", task_id)),
            device_id=str(raw.get("device_id", "")),
            session_id=str(raw.get("session_id", "")),
            ok=bool(raw.get("ok")),
            result=dict(raw.get("result") or {}),
            error_code=raw.get("error_code"),
            received_at=datetime.now(timezone.utc),
        )
        ev_raw = raw.get("evidence")
        ev = VerificationEvidence.model_validate(ev_raw) if isinstance(ev_raw, dict) else None
        reply = str(raw.get("reply") or "")
        return env, ev, reply
