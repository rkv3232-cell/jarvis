"""Executable FastAPI JARVIS Core (Prompt 02 Part 4).

Safety & architecture rules:
- Binds to localhost by default (enforced by launcher scripts/start_brain.ps1).
- Fail-closed Bearer authentication on protected routes (missing server token -> 503).
- Authentication runs via FastAPI dependency BEFORE body validation (401 before 422).
- Separate liveness (/health) from readiness (/ready).
- Zero automatic cloud provider calls during startup.
- Scoped per-client WebSocket task progress (no unrelated broadcasts).
- Runs blocking SQLite/native operations off the event loop via asyncio.to_thread.
"""

from __future__ import annotations

import asyncio
import hmac
import os
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from adapters.base import get_planned_adapter_registry
from adapters.native_windows import NativeWindowsAdapter
from core.contracts import ChannelType, IncomingCommand, TargetDevice, UserIdentity
from core.model_router import ModelRouter, load_routing_config
from core.orchestrator import CommandOrchestrator
from core.policy_engine import PolicyEngine, redact_secrets
from core.skill_registry import SkillRegistry
from core.task_journal import JournalTask, TaskJournal, resolve_default_data_dir
from core.task_recovery import recover_after_restart
from devices.device_registry import DeviceRegistry
from devices.node_protocol import DeviceRegisterRequest, HeartbeatRequest

CORE_VERSION = "0.2.0"


class CommandRequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=1, max_length=2000)
    request_id: Optional[str] = Field(default=None, max_length=128)
    idempotency_key: Optional[str] = Field(default=None, max_length=128)
    target: TargetDevice = TargetDevice.AUTO
    channel: ChannelType = ChannelType.DESKTOP_HUD

    @field_validator("text")
    @classmethod
    def reject_whitespace_only(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Command text cannot be empty or whitespace-only.")
        return stripped


class _ScopedWebSocketHub:
    """Delivers task progress events strictly to the owning actor_ref."""

    def __init__(self) -> None:
        self._clients: dict[str, tuple[WebSocket, str]] = {}

    def register(self, client_id: str, ws: WebSocket, actor_ref: str) -> None:
        self._clients[client_id] = (ws, actor_ref)

    def unregister(self, client_id: str) -> None:
        self._clients.pop(client_id, None)

    async def publish_for_actor(self, actor_ref: str, payload: dict[str, Any]) -> None:
        dead: list[str] = []
        for cid, (ws, owner_ref) in list(self._clients.items()):
            if owner_ref != actor_ref:
                continue
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(cid)
        for cid in dead:
            self._clients.pop(cid, None)


def create_app(
    *,
    repo_root: Optional[Path] = None,
    data_dir: Optional[Path] = None,
    auth_token: Optional[str] = None,
    owner_actor_ref: str = "owner-raj",
    local_device_id: str = "raj-laptop-node",
    local_device_role: TargetDevice = TargetDevice.LAPTOP,
    register_local_device: bool = False,
) -> FastAPI:
    """Create a fully wired, isolated-friendly FastAPI JARVIS Core instance."""
    root = Path(repo_root) if repo_root else Path(__file__).resolve().parent.parent
    runtime_dir = Path(data_dir) if data_dir else resolve_default_data_dir(root)
    runtime_dir.mkdir(parents=True, exist_ok=True)
    started_at = time.monotonic()
    configured_token = auth_token if auth_token is not None else os.environ.get("JARVIS_CORE_TOKEN", "")

    journal = TaskJournal(runtime_dir / "task_journal.db")
    devices = DeviceRegistry(runtime_dir / "device_registry.db")
    policy = PolicyEngine()
    windows_adapter = NativeWindowsAdapter(
        device_id=local_device_id,
        qa_dir=runtime_dir / "qa_sandbox",
    )
    skills = SkillRegistry(root, windows_adapter)
    ws_hub = _ScopedWebSocketHub()
    main_loop_ref: dict[str, Optional[asyncio.AbstractEventLoop]] = {"loop": None}

    def _on_task_event(task: JournalTask, reply: str) -> None:
        loop = main_loop_ref["loop"]
        if loop is None or loop.is_closed():
            return
        payload = {
            "type": "task_update",
            "task_id": task.task_id,
            "state": task.state.value,
            "reply": redact_secrets(reply),
            "updated_at": task.updated_at,
        }
        try:
            asyncio.run_coroutine_threadsafe(ws_hub.publish_for_actor(task.actor_ref, payload), loop)
        except Exception:
            pass

    orchestrator = CommandOrchestrator(
        journal=journal,
        policy=policy,
        devices=devices,
        windows_adapter=windows_adapter,
        skills=skills,
        local_device_role=local_device_role,
        event_hook=_on_task_event,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        main_loop_ref["loop"] = asyncio.get_running_loop()
        # Recover interrupted tasks safely on startup (no provider calls!)
        _app.state.last_recovery = await asyncio.to_thread(recover_after_restart, journal)
        if register_local_device:
            sess_id = f"sess-{uuid.uuid4().hex[:10]}"
            devices.register(
                DeviceRegisterRequest(
                    device_id=local_device_id,
                    device_class=local_device_role,
                    display_name="RAJ Laptop" if local_device_role == TargetDevice.LAPTOP else "RAJ PC",
                    session_id=sess_id,
                    capabilities=["hud.desktop", "native_windows", "telemetry"],
                    supported_actions=["device.status", "app.launch", "health.check", "file.qa"],
                    interactive_desktop=(os.name == "nt"),
                    node_version=CORE_VERSION,
                )
            )
            _app.state.local_session_id = sess_id
        yield
        main_loop_ref["loop"] = None

    app = FastAPI(title="JARVIS Core API", version=CORE_VERSION, lifespan=lifespan)
    app.state.journal = journal
    app.state.devices = devices
    app.state.windows_adapter = windows_adapter
    app.state.skills = skills
    app.state.orchestrator = orchestrator
    app.state.repo_root = root
    app.state.data_dir = runtime_dir
    app.state.last_recovery = None

    def _verify_token_raw(token: Optional[str]) -> UserIdentity:
        expected = (configured_token or "").strip()
        if not expected:
            raise HTTPException(
                status_code=503,
                detail="Server authentication token not configured (fail-closed).",
            )
        provided = (token or "").strip()
        if not provided or not hmac.compare_digest(provided, expected):
            raise HTTPException(status_code=401, detail="Unauthorized.")
        return UserIdentity(
            actor_ref=owner_actor_ref,
            channel=ChannelType.CLI,
            authenticated=True,
            is_owner=True,
        )

    def require_auth(authorization: Optional[str] = Header(default=None)) -> UserIdentity:
        token = None
        if authorization and authorization.lower().startswith("bearer "):
            token = authorization[7:].strip()
        return _verify_token_raw(token)

    @app.middleware("http")
    async def attach_request_id(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or f"req-{uuid.uuid4().hex[:12]}"
        request.state.request_id = req_id
        try:
            response = await call_next(request)
        except Exception as exc:
            return JSONResponse(
                status_code=500,
                content={
                    "ok": False,
                    "error_code": "INTERNAL_ERROR",
                    "message": redact_secrets(type(exc).__name__),
                    "request_id": req_id,
                },
            )
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    # --- Unauthenticated Liveness / Readiness / Version ---

    @app.get("/health")
    async def health() -> dict[str, Any]:
        """Pure liveness check — zero DB scans, zero network/provider calls."""
        return {
            "ok": True,
            "service": "jarvis-core",
            "version": CORE_VERSION,
            "uptime_sec": round(time.monotonic() - started_at, 2),
        }

    @app.get("/ready")
    async def ready() -> JSONResponse:
        """Readiness check verifying local journal, registry, and routing config."""
        checks: dict[str, bool] = {}
        try:
            checks["task_journal"] = await asyncio.to_thread(lambda: journal.schema_version() >= 1)
        except Exception:
            checks["task_journal"] = False
        try:
            await asyncio.to_thread(devices.list_devices)
            checks["device_registry"] = True
        except Exception:
            checks["device_registry"] = False
        try:
            cfg = await asyncio.to_thread(load_routing_config, root / "config" / "model_routing.yaml")
            checks["routing_config"] = bool(cfg.no_local_models)
        except Exception:
            checks["routing_config"] = False
        checks["auth_configured"] = bool((configured_token or "").strip())

        is_ready = all(checks.values())
        return JSONResponse(
            status_code=200 if is_ready else 503,
            content={
                "ready": is_ready,
                "checks": checks,
                "checked_at": datetime.now(timezone.utc).isoformat(),
            },
        )

    @app.get("/api/version")
    async def version() -> dict[str, Any]:
        return {
            "version": CORE_VERSION,
            "prd": "JARVIS_PC_FIRST_PRD v1.0",
            "no_local_models": True,
        }

    # --- Authenticated Core Endpoints ---

    @app.get("/api/capabilities", dependencies=[Depends(require_auth)])
    async def capabilities() -> dict[str, Any]:
        return {
            "native_windows": sorted(NativeWindowsAdapter.SUPPORTED_ACTIONS),
            "targets": [t.value for t in TargetDevice],
            "executable_skills": [s.name for s in skills.list_statuses() if s.runtime_ready],
            "planned_adapters": [a.adapter_id for a in get_planned_adapter_registry()],
        }

    @app.post("/api/commands")
    async def submit_command(
        request: Request,
        actor: UserIdentity = Depends(require_auth),
        body: CommandRequestBody = ...,  # Dependency runs before body validation -> 401 before 422!
    ) -> JSONResponse:
        req_id = body.request_id or getattr(request.state, "request_id", f"req-{uuid.uuid4().hex[:10]}")
        idem_key = body.idempotency_key or req_id
        cmd = IncomingCommand(
            request_id=req_id,
            idempotency_key=idem_key,
            actor=actor.model_copy(update={"channel": body.channel}),
            text=body.text,
            requested_target=body.target,
        )
        result = await asyncio.to_thread(orchestrator.handle_command, cmd)
        if result.get("error_code") == "IDEMPOTENCY_CONFLICT":
            return JSONResponse(status_code=409, content=result)
        return JSONResponse(status_code=200, content=result)

    @app.get("/api/tasks")
    async def list_tasks(
        actor: UserIdentity = Depends(require_auth),
        limit: int = Query(default=25, ge=1, le=200),
    ) -> dict[str, Any]:
        items = await asyncio.to_thread(journal.list_tasks, actor_ref=actor.actor_ref, limit=limit)
        return {"count": len(items), "tasks": [t.to_dict() for t in items]}

    @app.get("/api/tasks/{task_id}")
    async def get_task(task_id: str, actor: UserIdentity = Depends(require_auth)) -> dict[str, Any]:
        task = await asyncio.to_thread(journal.get_task, task_id)
        if task is None or task.actor_ref != actor.actor_ref:
            raise HTTPException(status_code=404, detail="Task not found.")
        return task.to_dict()

    @app.get("/api/tasks/{task_id}/events")
    async def get_task_events(task_id: str, actor: UserIdentity = Depends(require_auth)) -> dict[str, Any]:
        task = await asyncio.to_thread(journal.get_task, task_id)
        if task is None or task.actor_ref != actor.actor_ref:
            raise HTTPException(status_code=404, detail="Task not found.")
        events = await asyncio.to_thread(journal.get_events, task_id, actor_ref=actor.actor_ref)
        return {"task_id": task_id, "count": len(events), "events": events}

    @app.post("/api/tasks/{task_id}/cancel")
    async def cancel_task(task_id: str, actor: UserIdentity = Depends(require_auth)) -> dict[str, Any]:
        task = await asyncio.to_thread(journal.get_task, task_id)
        if task is None or task.actor_ref != actor.actor_ref:
            raise HTTPException(status_code=404, detail="Task not found.")
        updated = await asyncio.to_thread(journal.request_cancel, task_id)
        return {"ok": True, "task": updated.to_dict()}

    @app.get("/api/devices", dependencies=[Depends(require_auth)])
    async def list_devices() -> dict[str, Any]:
        items = await asyncio.to_thread(lambda: [d.to_dict() for d in devices.list_devices()])
        return {"count": len(items), "devices": items}

    @app.post("/api/devices/register", dependencies=[Depends(require_auth)])
    async def register_device(req: DeviceRegisterRequest) -> dict[str, Any]:
        rec = await asyncio.to_thread(devices.register, req)
        return {"ok": True, "device": rec.to_dict()}

    @app.post("/api/devices/heartbeat", dependencies=[Depends(require_auth)])
    async def device_heartbeat(hb: HeartbeatRequest) -> JSONResponse:
        ok, code, rec = await asyncio.to_thread(devices.record_heartbeat, hb)
        if not ok:
            status_code = 404 if code == "DEVICE_NOT_REGISTERED" else 409
            return JSONResponse(status_code=status_code, content={"ok": False, "error_code": code})
        return JSONResponse(status_code=200, content={"ok": True, "device": rec.to_dict() if rec else None})

    @app.get("/api/providers/status", dependencies=[Depends(require_auth)])
    async def providers_status() -> dict[str, Any]:
        cfg = await asyncio.to_thread(load_routing_config, root / "config" / "model_routing.yaml")
        router = ModelRouter(cfg)
        return {
            "no_local_models": cfg.no_local_models,
            "free_first": cfg.free_first,
            "paid_usage_enabled": cfg.budget.paid_usage_enabled,
            "providers": router.summarize_health(),
        }

    @app.get("/api/skills", dependencies=[Depends(require_auth)])
    async def list_skills() -> dict[str, Any]:
        statuses = [s.to_dict() for s in skills.list_statuses()]
        return {
            "total": len(statuses),
            "handler_registered_count": sum(1 for s in statuses if s["handler_registered"]),
            "runtime_ready_count": sum(1 for s in statuses if s["runtime_ready"]),
            "skills": statuses,
        }

    @app.get("/api/system/status", dependencies=[Depends(require_auth)])
    async def system_status() -> dict[str, Any]:
        data, ev = await asyncio.to_thread(skills.execute_skill, "system-doctor")
        return {
            "ok": bool(ev and ev.passed),
            "evidence": ev.model_dump(mode="json") if ev else None,
            "status": data,
        }

    @app.websocket("/ws/tasks")
    async def ws_tasks(ws: WebSocket) -> None:
        auth_header = ws.headers.get("authorization", "")
        token = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else ""
        try:
            actor = _verify_token_raw(token)
        except HTTPException:
            await ws.close(code=1008)
            return
        await ws.accept()
        client_id = f"ws-{uuid.uuid4().hex[:10]}"
        ws_hub.register(client_id, ws, actor.actor_ref)
        try:
            await ws.send_json({"type": "connected", "actor_ref": actor.actor_ref})
            while True:
                msg = await ws.receive_text()
                if msg.strip().lower() == "ping":
                    await ws.send_json({"type": "pong"})
        except WebSocketDisconnect:
            pass
        finally:
            ws_hub.unregister(client_id)

    return app


def get_default_app() -> FastAPI:
    register_local = os.environ.get("JARVIS_REGISTER_LOCAL", "").strip() == "1"
    role_env = os.environ.get("JARVIS_DEVICE_ROLE", "LAPTOP").strip().upper()
    role = TargetDevice.PC if role_env == "PC" else TargetDevice.LAPTOP
    device_id = os.environ.get("JARVIS_DEVICE_ID", "raj-pc-primary" if role == TargetDevice.PC else "raj-laptop-node").strip()
    return create_app(
        local_device_id=device_id,
        local_device_role=role,
        register_local_device=register_local,
    )
