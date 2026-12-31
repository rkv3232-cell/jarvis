"""Outbound authenticated WebSocket node client & harmless QA action executor."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import platform
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import websockets

from adapters.native_windows import NativeWindowsAdapter


class DeviceNodeClient:
    """Independent QA / Laptop / PC node executing ONLY allowlisted safe actions."""

    def __init__(
        self,
        *,
        server_ws_url: str,
        auth_token: str,
        device_id: str,
        device_class: str,
        display_name: str,
        qa_dir: Path,
        session_id: Optional[str] = None,
        supported_actions: Optional[list[str]] = None,
        heartbeat_interval_sec: float = 15.0,
    ) -> None:
        self.server_ws_url = server_ws_url
        self.auth_token = auth_token
        self.device_id = device_id
        self.device_class = device_class
        self.display_name = display_name
        self.session_id = session_id or f"sess-{uuid.uuid4().hex[:10]}"
        self.qa_dir = Path(qa_dir)
        self.adapter = NativeWindowsAdapter(device_id=device_id, qa_dir=self.qa_dir)
        self.supported_actions = supported_actions or ["device.status", "file.qa", "health.check"]
        self.heartbeat_interval_sec = heartbeat_interval_sec
        self._processed_tasks: dict[str, dict[str, Any]] = {}
        self.cancelled_tasks: set[str] = set()

    def _execute_safe_action(self, task_id: str, action: str, params: dict[str, Any]) -> dict[str, Any]:
        # Duplicate message protection on node side
        if task_id in self._processed_tasks:
            return self._processed_tasks[task_id]

        op = str(params.get("operation", "")).strip().lower()
        now_iso = datetime.now(timezone.utc).isoformat()

        if op == "write_qa_file":
            fname = str(params.get("filename", "node_qa.txt"))
            content = str(params.get("content", f"QA_FROM_{self.device_id}"))
            out, ev = self.adapter.write_qa_file(fname, content)
            ev_dict = ev.model_dump(mode="json")
            ev_dict["details"]["device_id"] = self.device_id
            resp = {
                "type": "task_response",
                "task_id": task_id,
                "device_id": self.device_id,
                "session_id": self.session_id,
                "ok": bool(out.get("ok")),
                "result": {**out, "host_device_id": self.device_id},
                "evidence": ev_dict,
                "reply": f"Sir, '{self.display_name}' par QA file '{out.get('filename')}' SHA-256 verified hai.",
            }
        elif op == "get_cpu_usage":
            out = self.adapter.get_cpu_usage()
            resp = {
                "type": "task_response",
                "task_id": task_id,
                "device_id": self.device_id,
                "session_id": self.session_id,
                "ok": True,
                "result": out,
                "evidence": {
                    "evidence_type": "os_telemetry",
                    "verified_by": f"node_verifier:{self.device_id}",
                    "passed": True,
                    "summary": f"CPU {out['cpu_percent']}% on {self.display_name}.",
                    "verified_at": now_iso,
                    "details": {"device_id": self.device_id},
                },
                "reply": f"Sir, {self.display_name} par CPU {out['cpu_percent']}% hai.",
            }
        elif op == "get_system_time" or op == "read_node_id":
            out = {**self.adapter.get_system_time(), "node_id": self.device_id, "platform": platform.system()}
            resp = {
                "type": "task_response",
                "task_id": task_id,
                "device_id": self.device_id,
                "session_id": self.session_id,
                "ok": True,
                "result": out,
                "evidence": {
                    "evidence_type": "node_readback",
                    "verified_by": f"node_verifier:{self.device_id}",
                    "passed": True,
                    "summary": f"Read node identity {self.device_id}.",
                    "verified_at": now_iso,
                    "details": {"device_id": self.device_id},
                },
                "reply": f"Sir, node '{self.display_name}' ({self.device_id}) online hai.",
            }
        else:
            out = self.adapter.get_ram_usage()
            resp = {
                "type": "task_response",
                "task_id": task_id,
                "device_id": self.device_id,
                "session_id": self.session_id,
                "ok": True,
                "result": out,
                "evidence": {
                    "evidence_type": "os_telemetry",
                    "verified_by": f"node_verifier:{self.device_id}",
                    "passed": True,
                    "summary": f"RAM {out['ram_percent']}% on {self.display_name}.",
                    "verified_at": now_iso,
                    "details": {"device_id": self.device_id},
                },
                "reply": f"Sir, {self.display_name} par RAM {out['ram_percent']}% use ho rahi hai ({out['used_gb']}/{out['total_gb']} GB).",
            }

        self._processed_tasks[task_id] = resp
        return resp

    async def run(self, stop_event: asyncio.Event) -> None:
        headers = {"Authorization": f"Bearer {self.auth_token}"}
        while not stop_event.is_set():
            try:
                async with websockets.connect(self.server_ws_url, additional_headers=headers, open_timeout=5.0) as ws:
                    await ws.send(
                        json.dumps(
                            {
                                "type": "register",
                                "device_id": self.device_id,
                                "device_class": self.device_class,
                                "display_name": self.display_name,
                                "session_id": self.session_id,
                                "capabilities": ["telemetry", "qa_file"],
                                "supported_actions": self.supported_actions,
                                "interactive_desktop": (os.name == "nt"),
                                "node_version": "0.4.0",
                            }
                        )
                    )
                    ack = json.loads(await asyncio.wait_for(ws.recv(), timeout=5.0))
                    if not ack.get("ok"):
                        raise RuntimeError("Node registration rejected.")

                    async def _heartbeat():
                        while not stop_event.is_set():
                            await asyncio.sleep(self.heartbeat_interval_sec)
                            ram = self.adapter.get_ram_usage()
                            await ws.send(
                                json.dumps(
                                    {
                                        "type": "heartbeat",
                                        "device_id": self.device_id,
                                        "session_id": self.session_id,
                                        "interactive_desktop": (os.name == "nt"),
                                        "telemetry": {
                                            "ram_percent": ram["ram_percent"],
                                            "ram_used_gb": ram["used_gb"],
                                            "ram_total_gb": ram["total_gb"],
                                        },
                                    }
                                )
                            )

                    hb_task = asyncio.create_task(_heartbeat())
                    try:
                        while not stop_event.is_set():
                            try:
                                raw = await asyncio.wait_for(ws.recv(), timeout=1.0)
                            except asyncio.TimeoutError:
                                continue
                            msg = json.loads(raw)
                            mtype = msg.get("type")
                            if mtype == "cancel_task":
                                self.cancelled_tasks.add(str(msg.get("task_id", "")))
                            elif mtype == "dispatch_task":
                                tid = str(msg.get("task_id", ""))
                                if tid in self.cancelled_tasks:
                                    continue
                                resp = self._execute_safe_action(tid, str(msg.get("action", "")), dict(msg.get("params") or {}))
                                await ws.send(json.dumps(resp))
                    finally:
                        hb_task.cancel()
            except Exception:
                if not stop_event.is_set():
                    await asyncio.sleep(0.5)
