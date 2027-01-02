"""Executable FastAPI JARVIS Core (v0.3.0).

Adds v0.3.0 endpoints while preserving every v0.2.0 endpoint and safety guarantee:
- POST /api/chat
- POST /api/chat/stream (SSE)
- GET  /api/conversations
- GET  /api/conversations/{conversation_id}
- GET  /api/memory/search
- POST /api/memory
- POST /api/documents/analyze
- GET  /api/channels/status
- GET  /api/providers/capabilities
"""

from __future__ import annotations

import asyncio
import base64
import hmac
import json
import os
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from adapters.base import get_planned_adapter_registry
from adapters.external_cua import list_external_cua_statuses
from adapters.hermes_adapter import HermesAdapter
from adapters.native_windows import NativeWindowsAdapter
from adapters.openclaw_adapter import OpenClawAdapter
from channels.telegram.adapter import TelegramChannelAdapter
from channels.telegram.authorization import TelegramAuthConfig
from channels.telegram.receiver import TelegramOffsetStore
from channels.telegram.status_store import TelegramStatusStore
from core.contracts import ChannelType, IncomingCommand, TargetDevice, UserIdentity
from core.conversation_engine import ConversationEngine
from core.model_router import ModelRouter, load_routing_config
from core.orchestrator import CommandOrchestrator, RemoteTransport
from core.policy_engine import PolicyEngine, redact_secrets
from core.scheduler import ProactiveScheduler
from core.scheduler_worker import SchedulerWorker
from core.skill_registry import SkillRegistry
from core.task_journal import JournalTask, TaskJournal, resolve_default_data_dir
from core.task_recovery import recover_after_restart
from research.service import ResearchService
from devices.command_dispatcher import CommandDispatcher
from devices.device_registry import DeviceRegistry
from devices.node_protocol import DeviceRegisterRequest, DeviceTelemetry, HeartbeatRequest
from devices.remote_transport import WebSocketRemoteTransport
from documents.document_policy import MAX_DOCUMENT_BYTES
from documents.document_qa import answer_document_question
from documents.extractor import extract_document
from documents.validator import DocumentValidationError
from memory.app_memory import AppMemoryStore
from memory.conversation_store import ConversationStore
from memory.preference_store import PreferenceStore
from memory.project_memory import ProjectMemoryStore
from memory.session_store import SessionStore
from providers.base import ProviderError, ProviderRequest
from providers.free_model_router import classify_free_model, recommend_free_routes
from providers.free_tier_policy import evaluate_model_eligibility
from providers.provider_registry import ProviderRegistry
from providers.secret_store import ProviderSecretStore
from computer_use.service import ComputerUseService
from voice.voice_service import VoiceService

CORE_VERSION = "1.0.0-rc4"


class ComputerWindowActionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hwnd: int = Field(..., ge=1)
    action: str = Field(..., pattern="^(focus|minimize|maximize|restore)$")


class ComputerCaptureBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hwnd: int = Field(..., ge=1)
    explicit_window_selected: bool = True
    one_shot_only: bool = True


class ComputerCropBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    frame_id: str = Field(..., min_length=4, max_length=64)
    x: int = Field(default=0, ge=0, le=3840)
    y: int = Field(default=0, ge=0, le=2160)
    width: int = Field(..., ge=1, le=3840)
    height: int = Field(..., ge=1, le=2160)


class ComputerWorkflowBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(
        ...,
        pattern="^(real_notepad|ms_notepad|real_calculator|ms_calculator|calc_gui|public_docs_browser|docs_browser|python_docs|cancel_proof|cancellation_proof|workflow_d_v2|screen_v2|vision_v2|workflow_a|workflow_b|workflow_c|workflow_d|workflow_e|editor|notepad|calculator|calc|browser|screen|vision|offline_pc)$",
    )
    marker_text: Optional[str] = Field(default=None, max_length=240)


class ComputerFileBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    op: str = Field(..., pattern="^(list_dir|create_folder|create_file|read_file|append_file|save_as|verify_content|compare_hashes)$")
    path: str = Field(default=".", max_length=240)
    target_path: Optional[str] = Field(default=None, max_length=240)
    content: Optional[str] = Field(default=None, max_length=16000)
    overwrite: bool = False


class VoiceTranscribeBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    audio_base64: str = Field(..., min_length=1, max_length=3_000_000)
    stt_provider_id: str = Field(default="groq_whisper_stt", pattern="^(sarvam_stt|groq_whisper_stt|windows_sapi_stt)$")
    language_hint: str = Field(default="hi-IN", max_length=20)
    privacy_mode: str = Field(default="local_only", pattern="^(local_only|cloud_chat|private_session)$")
    explicit_audio_consent: bool = False
    one_shot_private_approval: bool = False


class VoiceSpeakBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=1, max_length=2000)
    tts_provider_id: str = Field(default="windows_sapi_tts", pattern="^(windows_sapi_tts|edge_tts_opt_in|sarvam_tts)$")
    voice_id: Optional[str] = Field(default=None, max_length=160)
    rate: int = Field(default=0, ge=-6, le=6)
    output_mode: str = Field(default="short_summary", pattern="^(text_only|voice_commands_only|short_summary|speak_all)$")
    is_voice_command: bool = True
    privacy_mode: str = Field(default="local_only", pattern="^(local_only|cloud_chat|private_session)$")
    explicit_audio_consent: bool = False


class ProviderConfigureBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_id: str = Field(..., pattern="^(groq_cloud|gemini_cloud|openrouter_cloud)$")
    api_key: Optional[str] = Field(default=None, max_length=512)
    model: Optional[str] = Field(default=None, max_length=160)
    model_eligibility: Optional[str] = Field(default=None, pattern="^(verified_free|unknown|paid)$")
    enabled: Optional[bool] = None
    priority: Optional[int] = Field(default=None, ge=1, le=10)
    free_tier_only: Optional[bool] = None


class ProviderRemoveKeyBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmed: bool = False


class ReminderCreateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1, max_length=240)
    due_at_iso: str = Field(..., min_length=10, max_length=64)
    priority: str = Field(default="normal", pattern="^(low|normal|critical)$")
    missed_policy: str = Field(default="fire_once", pattern="^(fire_once|skip)$")


class ResearchFetchBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    urls: list[str] = Field(..., min_length=1, max_length=10)
    max_excerpt_chars: int = Field(default=600, ge=100, le=2000)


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


class ChatRequestBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[str] = Field(default=None, max_length=128)
    target: TargetDevice = TargetDevice.AUTO
    request_id: Optional[str] = Field(default=None, max_length=128)
    allow_cloud_chat: bool = False
    privacy_mode: Optional[str] = Field(default=None, pattern="^(local_only|cloud_chat|private_session)$")
    include_safe_history: bool = False
    explicit_outbound_approval: bool = False
    manual_model: Optional[str] = Field(default=None, max_length=160)

    @field_validator("text")
    @classmethod
    def reject_ws(cls, value: str) -> str:
        s = value.strip()
        if not s:
            raise ValueError("Chat text cannot be empty or whitespace-only.")
        return s


class ConversationRenameBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1, max_length=120)

    @field_validator("title")
    @classmethod
    def reject_blank_title(cls, value: str) -> str:
        s = value.strip()
        if not s:
            raise ValueError("Conversation title cannot be empty.")
        return s


class MemoryWriteBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str = Field(default="fact", pattern="^(fact|preference|project)$")
    key: str = Field(..., min_length=1, max_length=128)
    content: str = Field(..., min_length=1, max_length=1500)
    project_id: Optional[str] = Field(default=None, max_length=128)


class DocumentAnalyzeBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str = Field(..., min_length=1, max_length=255)
    content_base64: str = Field(..., min_length=1, max_length=7_500_000)
    question: str = Field(default="Give a short summary.", min_length=1, max_length=500)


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
    remote_transport: Optional[RemoteTransport] = None,
    provider_registry: Optional[ProviderRegistry] = None,
    scheduler_sink: Optional[Any] = None,
    enable_scheduler_worker: bool = True,
    scheduler_poll_sec: float = 1.0,
    research_service: Optional[ResearchService] = None,
) -> FastAPI:
    """Create a fully wired, isolated-friendly FastAPI JARVIS Core v0.5.0 instance."""
    root = Path(repo_root) if repo_root else Path(__file__).resolve().parent.parent
    runtime_dir = Path(data_dir) if data_dir else resolve_default_data_dir(root)
    runtime_dir.mkdir(parents=True, exist_ok=True)
    started_at = time.monotonic()
    configured_token = auth_token if auth_token is not None else os.environ.get("JARVIS_CORE_TOKEN", "")

    journal = TaskJournal(runtime_dir / "task_journal.db")
    devices = DeviceRegistry(runtime_dir / "device_registry.db")
    app_memory = AppMemoryStore(runtime_dir / "app_memory.db")
    conversations = ConversationStore(runtime_dir / "conversations.db")
    sessions = SessionStore(runtime_dir / "sessions.db")
    preferences = PreferenceStore(runtime_dir / "preferences.db")
    projects = ProjectMemoryStore(runtime_dir / "project_memory.db")
    scheduler = ProactiveScheduler(runtime_dir / "scheduler.db", sink=scheduler_sink)
    scheduler_worker = SchedulerWorker(
        scheduler,
        lock_path=runtime_dir / "scheduler_worker.lock",
        poll_interval_sec=scheduler_poll_sec,
    )
    tg_offsets = TelegramOffsetStore(runtime_dir / "telegram_offsets.db")
    tg_status = TelegramStatusStore(runtime_dir / "telegram_status.db")
    research_svc = research_service or ResearchService()
    providers = provider_registry if provider_registry is not None else ProviderRegistry(secret_store=ProviderSecretStore(runtime_dir))
    secret_store = providers.secret_store if providers.secret_store is not None else ProviderSecretStore(runtime_dir)
    voice_svc = VoiceService(secret_store=secret_store)
    computer_svc = ComputerUseService(repo_root=root, qa_dir=runtime_dir / "qa_sandbox", device_id=local_device_id)
    dispatcher = CommandDispatcher()
    active_transport = remote_transport if remote_transport is not None else WebSocketRemoteTransport(dispatcher)

    policy = PolicyEngine()
    windows_adapter = NativeWindowsAdapter(
        device_id=local_device_id,
        qa_dir=runtime_dir / "qa_sandbox",
    )
    skills = SkillRegistry(
        root,
        windows_adapter,
        app_memory=app_memory,
        scheduler=scheduler,
        research_service=research_svc,
    )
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
        local_device_id=local_device_id,
        local_device_role=local_device_role,
        remote_transport=active_transport,
        event_hook=_on_task_event,
    )
    engine = ConversationEngine(
        repo_root=root,
        orchestrator=orchestrator,
        conversations=conversations,
        sessions=sessions,
        preferences=preferences,
        projects=projects,
        app_memory=app_memory,
        provider_registry=providers,
        computer_service=computer_svc,
    )
    telegram = TelegramChannelAdapter(
        engine=engine,
        auth=TelegramAuthConfig.from_env(),
        offset_store=tg_offsets,
        status_store=tg_status,
        core_version=CORE_VERSION,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        main_loop_ref["loop"] = asyncio.get_running_loop()
        _app.state.last_recovery = await asyncio.to_thread(recover_after_restart, journal)
        if enable_scheduler_worker:
            await scheduler_worker.start()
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
        try:
            yield
        finally:
            main_loop_ref["loop"] = None
            if enable_scheduler_worker:
                await scheduler_worker.stop()
            await providers.aclose()
            journal.close()
            devices.close()
            conversations.close()
            sessions.close()
            scheduler.close()
            tg_status.close()

    app = FastAPI(title="JARVIS Core API", version=CORE_VERSION, lifespan=lifespan)
    app.state.journal = journal
    app.state.devices = devices
    app.state.app_memory = app_memory
    app.state.conversations = conversations
    app.state.preferences = preferences
    app.state.projects = projects
    app.state.windows_adapter = windows_adapter
    app.state.skills = skills
    app.state.orchestrator = orchestrator
    app.state.engine = engine
    app.state.telegram = telegram
    app.state.tg_status = tg_status
    app.state.providers = providers
    app.state.secret_store = secret_store
    app.state.dispatcher = dispatcher
    app.state.scheduler = scheduler
    app.state.scheduler_worker = scheduler_worker
    app.state.research_service = research_svc
    app.state.repo_root = root
    app.state.data_dir = runtime_dir
    app.state.active_workers = {}  # task_id -> threading.Event (for live RUNNING-task stop)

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

    # --- Public Liveness / Readiness / Version ---

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "ok": True,
            "service": "jarvis-core",
            "version": CORE_VERSION,
            "uptime_sec": round(time.monotonic() - started_at, 2),
        }

    @app.get("/ready")
    async def ready() -> JSONResponse:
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

    # --- Core v0.2.0 Authenticated Endpoints ---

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
        body: CommandRequestBody = ...,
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
        cancel_ev = app.state.active_workers.get(task_id)
        if cancel_ev is not None:
            cancel_ev.set()
        updated = await asyncio.to_thread(journal.request_cancel, task_id)
        return {"ok": True, "task": updated.to_dict(), "worker_signaled": bool(cancel_ev is not None)}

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
            "local_ready_count": sum(1 for s in statuses if s["local_verified"]),
            "full_capability_ready_count": sum(1 for s in statuses if s["full_capability_ready"]),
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

    # --- New v0.3.0 Authenticated Endpoints ---

    def _default_cloud_route() -> list[str]:
        try:
            ordered = providers.ordered_route()
            if ordered:
                return ordered
            cfg = load_routing_config(root / "config" / "model_routing.yaml")
            chain = list(cfg.routes.get("fast_chat") or [])
            for pid in ("openrouter_cloud", "gemini_cloud", "groq_cloud"):
                if pid not in chain:
                    chain.append(pid)
            return chain
        except Exception:
            return ["groq_cloud", "gemini_cloud", "openrouter_cloud"]

    @app.post("/api/chat")
    async def chat_endpoint(
        request: Request,
        actor: UserIdentity = Depends(require_auth),
        body: ChatRequestBody = ...,
    ) -> dict[str, Any]:
        req_id = body.request_id or getattr(request.state, "request_id", f"chat-{uuid.uuid4().hex[:10]}")
        route_chain = _default_cloud_route() if (body.allow_cloud_chat or body.privacy_mode == "cloud_chat" or body.explicit_outbound_approval) else None
        return await engine.process_message(
            actor=actor,
            text=body.text,
            conversation_id=body.conversation_id,
            target=body.target,
            request_id=req_id,
            allow_cloud_chat=body.allow_cloud_chat,
            privacy_mode=body.privacy_mode,
            include_safe_history=body.include_safe_history,
            explicit_outbound_approval=body.explicit_outbound_approval,
            manual_model=body.manual_model,
            cloud_route=route_chain,
        )

    @app.post("/api/chat/stream")
    async def chat_stream_endpoint(
        request: Request,
        actor: UserIdentity = Depends(require_auth),
        body: ChatRequestBody = ...,
    ) -> StreamingResponse:
        req_id = body.request_id or getattr(request.state, "request_id", f"chat-{uuid.uuid4().hex[:10]}")
        route_chain = _default_cloud_route() if (body.allow_cloud_chat or body.privacy_mode == "cloud_chat" or body.explicit_outbound_approval) else None
        cancel_ev = asyncio.Event()

        async def _sse():
            try:
                async for ev_type, payload in engine.stream_message(
                    actor=actor,
                    text=body.text,
                    conversation_id=body.conversation_id,
                    target=body.target,
                    request_id=req_id,
                    allow_cloud_chat=body.allow_cloud_chat,
                    privacy_mode=body.privacy_mode,
                    include_safe_history=body.include_safe_history,
                    explicit_outbound_approval=body.explicit_outbound_approval,
                    manual_model=body.manual_model,
                    cloud_route=route_chain,
                    cancel_event=cancel_ev,
                ):
                    if await request.is_disconnected():
                        cancel_ev.set()
                        break
                    yield f"event: {ev_type}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
            except asyncio.CancelledError:
                cancel_ev.set()
                raise

        return StreamingResponse(
            _sse(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.get("/api/conversations")
    async def list_conversations(
        actor: UserIdentity = Depends(require_auth),
        limit: int = Query(default=20, ge=1, le=50),
    ) -> dict[str, Any]:
        convs = await asyncio.to_thread(conversations.list_conversations, actor_ref=actor.actor_ref, limit=limit)
        return {"count": len(convs), "conversations": convs}

    @app.get("/api/conversations/{conversation_id}")
    async def get_conversation(
        conversation_id: str,
        actor: UserIdentity = Depends(require_auth),
        limit: int = Query(default=20, ge=1, le=100),
    ) -> dict[str, Any]:
        msgs = await asyncio.to_thread(conversations.get_messages, actor_ref=actor.actor_ref, conversation_id=conversation_id, limit=limit)
        if not msgs:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        return {"conversation_id": conversation_id, "count": len(msgs), "messages": msgs}

    @app.post("/api/conversations/{conversation_id}/rename")
    async def rename_conversation(
        conversation_id: str,
        actor: UserIdentity = Depends(require_auth),
        body: ConversationRenameBody = ...,
    ) -> dict[str, Any]:
        updated = await asyncio.to_thread(
            conversations.rename_conversation,
            actor_ref=actor.actor_ref,
            conversation_id=conversation_id,
            title=body.title,
        )
        if updated is None:
            raise HTTPException(status_code=404, detail="Conversation not found.")
        return {"ok": True, "conversation": updated}

    @app.get("/api/memory/search")
    async def memory_search_endpoint(
        actor: UserIdentity = Depends(require_auth),
        q: str = Query(..., min_length=1, max_length=200),
        project_id: Optional[str] = Query(default=None, max_length=128),
        limit: int = Query(default=5, ge=1, le=20),
    ) -> dict[str, Any]:
        return await asyncio.to_thread(
            engine.retriever.retrieve,
            actor_ref=actor.actor_ref,
            query=q,
            project_id=project_id,
            limit=limit,
            include_historical=False,
        )

    @app.post("/api/memory")
    async def memory_write_endpoint(
        actor: UserIdentity = Depends(require_auth),
        body: MemoryWriteBody = ...,
    ) -> dict[str, Any]:
        if body.category == "preference":
            saved = await asyncio.to_thread(
                preferences.set_preference,
                actor_ref=actor.actor_ref,
                pref_key=body.key,
                pref_value=body.content,
            )
        elif body.category == "project":
            saved = await asyncio.to_thread(
                projects.upsert,
                actor_ref=actor.actor_ref,
                project_id=(body.project_id or "jarvis"),
                fact_key=body.key,
                fact_value=body.content,
            )
        else:
            saved = await asyncio.to_thread(
                app_memory.write,
                scope=actor.actor_ref,
                key=body.key,
                content=body.content,
            )
        return {"ok": True, "memory": saved}

    @app.post("/api/documents/analyze", dependencies=[Depends(require_auth)])
    async def documents_analyze_endpoint(body: DocumentAnalyzeBody) -> JSONResponse:
        try:
            raw_bytes = base64.b64decode(body.content_base64, validate=True)
        except Exception:
            return JSONResponse(status_code=400, content={"ok": False, "error_code": "INVALID_BASE64"})
        try:
            doc = await asyncio.to_thread(extract_document, body.filename, raw_bytes)
            qa = await asyncio.to_thread(answer_document_question, doc, body.question)
            return JSONResponse(status_code=200, content=qa)
        except DocumentValidationError as exc:
            return JSONResponse(status_code=400, content={"ok": False, "error_code": exc.code, "message": exc.message})

    @app.get("/api/channels/status", dependencies=[Depends(require_auth)])
    async def channels_status() -> dict[str, Any]:
        return {"channels": [telegram.status()]}

    @app.get("/api/mesh/health", dependencies=[Depends(require_auth)])
    async def mesh_health() -> dict[str, Any]:
        return {"nodes": dispatcher.health.snapshot()}

    @app.get("/api/reminders")
    async def list_reminders(actor: UserIdentity = Depends(require_auth)) -> dict[str, Any]:
        items = await asyncio.to_thread(scheduler.list_reminders, actor_ref=actor.actor_ref)
        return {"count": len(items), "reminders": items}

    @app.post("/api/reminders")
    async def create_reminder_endpoint(
        body: ReminderCreateBody,
        actor: UserIdentity = Depends(require_auth),
    ) -> JSONResponse:
        try:
            due = datetime.fromisoformat(body.due_at_iso)
            if due.tzinfo is None:
                due = due.replace(tzinfo=timezone.utc)
        except ValueError:
            return JSONResponse(status_code=400, content={"ok": False, "error_code": "INVALID_DUE_AT"})
        rem = await asyncio.to_thread(
            scheduler.create_reminder,
            actor_ref=actor.actor_ref,
            title=body.title,
            due_at=due,
            priority=body.priority,
            missed_policy=body.missed_policy,
        )
        return JSONResponse(status_code=200, content={"ok": True, "reminder": rem})

    @app.get("/api/scheduler/status", dependencies=[Depends(require_auth)])
    async def scheduler_status() -> dict[str, Any]:
        return scheduler_worker.status()

    @app.get("/api/adapters/status", dependencies=[Depends(require_auth)])
    async def adapters_status() -> dict[str, Any]:
        return {
            "hermes": HermesAdapter().detect_installation(),
            "openclaw": OpenClawAdapter(native_telegram_active=bool(telegram.status().get("polling_active"))).detect_installation(),
            "external_cua": list_external_cua_statuses(),
            "research": research_svc.status(),
        }

    @app.post("/api/research/fetch", dependencies=[Depends(require_auth)])
    async def research_fetch_endpoint(body: ResearchFetchBody) -> JSONResponse:
        res = await asyncio.to_thread(research_svc.research_urls, body.urls, max_excerpt_chars=body.max_excerpt_chars)
        return JSONResponse(status_code=200 if res.get("ok") else 400, content=res)

    @app.post("/api/reminders/{reminder_id}/cancel")
    async def cancel_reminder(reminder_id: str, actor: UserIdentity = Depends(require_auth)) -> dict[str, Any]:
        ok = await asyncio.to_thread(scheduler.cancel_reminder, reminder_id, actor_ref=actor.actor_ref)
        if not ok:
            raise HTTPException(status_code=404, detail="Reminder not found.")
        return {"ok": True, "reminder_id": reminder_id}

    @app.post("/api/documents/upload", dependencies=[Depends(require_auth)])
    async def documents_upload_endpoint(
        file: UploadFile = File(...),
        question: str = Form(default="Give a short summary."),
    ) -> JSONResponse:
        raw_bytes = await file.read(MAX_DOCUMENT_BYTES + 1)
        if len(raw_bytes) > MAX_DOCUMENT_BYTES:
            return JSONResponse(status_code=413, content={"ok": False, "error_code": "DOCUMENT_TOO_LARGE"})
        try:
            doc = await asyncio.to_thread(extract_document, file.filename or "", raw_bytes)
            qa = await asyncio.to_thread(answer_document_question, doc, question)
            return JSONResponse(status_code=200, content=qa)
        except DocumentValidationError as exc:
            return JSONResponse(status_code=400, content={"ok": False, "error_code": exc.code, "message": exc.message})

    @app.websocket("/ws/node")
    async def ws_node(ws: WebSocket) -> None:
        auth_header = ws.headers.get("authorization", "")
        token = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else ""
        try:
            _verify_token_raw(token)
        except HTTPException:
            await ws.close(code=1008)
            return
        await ws.accept()
        device_id = ""
        session_id = ""
        loop = asyncio.get_running_loop()
        try:
            reg_raw = await asyncio.wait_for(ws.receive_json(), timeout=10.0)
            if reg_raw.get("type") != "register":
                await ws.send_json({"ok": False, "error_code": "EXPECTED_REGISTER"})
                await ws.close(code=1008)
                return
            reg = DeviceRegisterRequest(
                device_id=reg_raw["device_id"],
                device_class=TargetDevice(reg_raw["device_class"]),
                display_name=reg_raw.get("display_name", reg_raw["device_id"]),
                session_id=reg_raw["session_id"],
                capabilities=reg_raw.get("capabilities", []),
                supported_actions=reg_raw.get("supported_actions", []),
                interactive_desktop=bool(reg_raw.get("interactive_desktop", False)),
                node_version=reg_raw.get("node_version", "0.4.0"),
            )
            await asyncio.to_thread(devices.register, reg)
            device_id = reg.device_id
            session_id = reg.session_id
            dispatcher.register_socket(device_id=device_id, session_id=session_id, ws=ws, loop=loop)
            await ws.send_json({"ok": True, "device_id": device_id, "session_id": session_id})

            while True:
                msg = await ws.receive_json()
                mtype = msg.get("type")
                if mtype == "heartbeat":
                    tel_raw = msg.get("telemetry")
                    tel = DeviceTelemetry.model_validate(tel_raw) if isinstance(tel_raw, dict) else None
                    hb = HeartbeatRequest(
                        device_id=str(msg.get("device_id", "")),
                        session_id=str(msg.get("session_id", "")),
                        interactive_desktop=bool(msg.get("interactive_desktop", False)),
                        telemetry=tel,
                    )
                    ok, code, _ = await asyncio.to_thread(devices.record_heartbeat, hb)
                    if ok:
                        dispatcher.health.on_heartbeat(device_id)
                    else:
                        await ws.send_json({"type": "error", "error_code": code})
                elif mtype == "task_response":
                    ok, code = dispatcher.resolve_response(msg, from_device_id=device_id, from_session_id=session_id)
                    if not ok:
                        await ws.send_json({"type": "error", "error_code": code})
        except (WebSocketDisconnect, asyncio.TimeoutError, Exception):
            pass
        finally:
            if device_id:
                dispatcher.unregister_socket(device_id=device_id, ws=ws)
                await asyncio.to_thread(devices.mark_offline, device_id)

    @app.get("/api/providers/capabilities", dependencies=[Depends(require_auth)])
    async def providers_capabilities() -> dict[str, Any]:
        return {
            "paid_usage_enabled": providers.paid_usage_enabled,
            "secret_storage_backend": secret_store.backend_name,
            "usage": providers.usage.snapshot(),
            "providers": providers.list_capabilities(),
        }

    @app.get("/api/providers/config", dependencies=[Depends(require_auth)])
    async def providers_config_get() -> dict[str, Any]:
        caps = providers.list_capabilities()
        live_ready = sum(
            1
            for c in caps
            if c.get("source_kind") == "live_cloud"
            and c.get("enabled")
            and c.get("configured")
            and c.get("model_configured")
            and c.get("model_eligibility") == "verified_free"
            and c.get("last_error_code") not in {"INVALID_CREDENTIALS", "QUOTA_EXHAUSTED"}
        )
        return {
            "paid_usage_enabled": providers.paid_usage_enabled,
            "secret_storage_backend": secret_store.backend_name,
            "budget": providers.budget.snapshot(),
            "live_ready_count": live_ready,
            "ai_configuration_required": live_ready == 0,
            "providers": caps,
        }

    @app.post("/api/providers/configure", dependencies=[Depends(require_auth)])
    async def providers_configure(body: ProviderConfigureBody) -> JSONResponse:
        pid = body.provider_id
        if providers.get_provider(pid) is None:
            return JSONResponse(status_code=404, content={"ok": False, "error_code": "UNKNOWN_PROVIDER"})
        patch: dict[str, Any] = {}
        key_updated = False
        if body.api_key is not None and body.api_key.strip():
            secret_store.set_key(pid, body.api_key.strip())
            patch["last_error_code"] = None
            key_updated = True
        if body.model is not None:
            patch["model"] = body.model.strip()
        if body.model_eligibility is not None:
            patch["model_eligibility"] = body.model_eligibility
        if body.enabled is not None:
            patch["enabled"] = bool(body.enabled)
        if body.priority is not None:
            patch["priority"] = int(body.priority)
        if body.free_tier_only is not None:
            patch["free_tier_only"] = bool(body.free_tier_only)
        if patch:
            secret_store.update_meta(pid, patch)
        providers.reload_from_store()
        # NEVER echo api_key back!
        return JSONResponse(
            status_code=200,
            content={
                "ok": True,
                "provider_id": pid,
                "key_updated": key_updated,
                "secret_storage_backend": secret_store.backend_name,
                "providers": providers.list_capabilities(),
            },
        )

    @app.post("/api/providers/{provider_id}/remove-key", dependencies=[Depends(require_auth)])
    async def providers_remove_key(provider_id: str, body: ProviderRemoveKeyBody) -> JSONResponse:
        if providers.get_provider(provider_id) is None:
            return JSONResponse(status_code=404, content={"ok": False, "error_code": "UNKNOWN_PROVIDER"})
        if not body.confirmed:
            return JSONResponse(status_code=400, content={"ok": False, "error_code": "CONFIRMATION_REQUIRED"})
        deleted = secret_store.delete_key(provider_id)
        secret_store.update_meta(provider_id, {"last_error_code": None, "last_success_at": None, "last_latency_ms": None})
        providers.reload_from_store()
        return JSONResponse(status_code=200, content={"ok": True, "provider_id": provider_id, "deleted": deleted})

    @app.post("/api/providers/{provider_id}/discover", dependencies=[Depends(require_auth)])
    async def providers_discover(provider_id: str) -> JSONResponse:
        prov = providers.get_provider(provider_id)
        if prov is None:
            return JSONResponse(status_code=404, content={"ok": False, "error_code": "UNKNOWN_PROVIDER"})
        if not prov.is_configured():
            return JSONResponse(status_code=400, content={"ok": False, "error_code": "MISSING_CREDENTIALS", "models": []})
        t0 = time.perf_counter()
        try:
            models = await prov.discover_models(timeout_sec=10.0)
            lat = round((time.perf_counter() - t0) * 1000.0, 2)
            secret_store.update_meta(provider_id, {"last_latency_ms": lat, "last_error_code": None})
            return JSONResponse(status_code=200, content={"ok": True, "provider_id": provider_id, "models": models[:40], "latency_ms": lat})
        except ProviderError as exc:
            secret_store.update_meta(provider_id, {"last_error_code": exc.code.value})
            return JSONResponse(status_code=200, content={"ok": False, "provider_id": provider_id, "error_code": exc.code.value, "message": exc.message, "models": []})

    @app.post("/api/providers/{provider_id}/test-connection", dependencies=[Depends(require_auth)])
    async def providers_test_connection(provider_id: str) -> JSONResponse:
        prov = providers.get_provider(provider_id)
        if prov is None:
            return JSONResponse(status_code=404, content={"ok": False, "error_code": "UNKNOWN_PROVIDER"})
        if not prov.is_configured():
            return JSONResponse(status_code=200, content={"ok": False, "provider_id": provider_id, "error_code": "MISSING_CREDENTIALS", "message": "API key configured nahi hai."})
        t0 = time.perf_counter()
        try:
            models = await prov.discover_models(timeout_sec=10.0)
            lat = round((time.perf_counter() - t0) * 1000.0, 2)
            secret_store.update_meta(provider_id, {"last_latency_ms": lat, "last_error_code": None})
            return JSONResponse(status_code=200, content={"ok": True, "provider_id": provider_id, "latency_ms": lat, "model_count": len(models), "source_kind": prov.source_kind})
        except ProviderError as exc:
            secret_store.update_meta(provider_id, {"last_error_code": exc.code.value})
            return JSONResponse(status_code=200, content={"ok": False, "provider_id": provider_id, "error_code": exc.code.value, "message": exc.message})

    @app.post("/api/providers/{provider_id}/test-generation", dependencies=[Depends(require_auth)])
    async def providers_test_generation(provider_id: str) -> JSONResponse:
        prov = providers.get_provider(provider_id)
        if prov is None:
            return JSONResponse(status_code=404, content={"ok": False, "error_code": "UNKNOWN_PROVIDER"})
        meta = secret_store.read_meta().get(provider_id) or {}
        elig_ok, elig_code, elig_msg = evaluate_model_eligibility(
            eligibility=str(meta.get("model_eligibility") or ("verified_free" if prov.free_tier else "unknown")),
            free_tier_only=bool(meta.get("free_tier_only", True)),
            paid_usage_enabled=providers.paid_usage_enabled,
        )
        if not elig_ok:
            return JSONResponse(status_code=403, content={"ok": False, "error_code": elig_code, "message": elig_msg})
        bud_ok, bud_msg = providers.budget.can_consume(estimated_tokens=192)
        if not bud_ok:
            return JSONResponse(status_code=429, content={"ok": False, "error_code": "BUDGET_EXHAUSTED", "message": bud_msg})
        if not prov.is_configured():
            return JSONResponse(status_code=200, content={"ok": False, "provider_id": provider_id, "error_code": "MISSING_CREDENTIALS", "message": "API key configured nahi hai."})
        req = ProviderRequest(
            messages=[{"role": "user", "content": "Reply with exactly: OK"}],
            max_tokens=192,
            temperature=0.0,
            timeout_sec=20.0,
            contains_private_context=False,
        )
        try:
            resp = await prov.generate(req)
            now_iso = datetime.now(timezone.utc).isoformat()
            providers.budget.record(requests=1, tokens=max(0, resp.usage.total_tokens or 192))
            secret_store.update_meta(
                provider_id,
                {"last_success_at": now_iso, "last_latency_ms": resp.latency_ms, "last_error_code": None},
            )
            return JSONResponse(
                status_code=200,
                content={
                    "ok": True,
                    "provider_id": provider_id,
                    "model": resp.model,
                    "source_kind": prov.source_kind,
                    "latency_ms": resp.latency_ms,
                    "last_success_at": now_iso,
                    "sample_reply": resp.text[:80],
                },
            )
        except ProviderError as exc:
            secret_store.update_meta(provider_id, {"last_error_code": exc.code.value})
            return JSONResponse(status_code=200, content={"ok": False, "provider_id": provider_id, "error_code": exc.code.value, "message": exc.message})

    _LIVE_FREE_MODEL_NOTES: dict[str, dict[str, str]] = {
        "liquid/lfm-3-1.7b:free": {"status": "live_verified", "note": "Verified working default (cost=0). Needs max_tokens>=128 because reasoning_tokens consume short budgets."},
        "nvidia/nemotron-3.5-lightning:free": {"status": "empty_on_low_budget", "note": "HTTP 200 (cost=0) but reasoning_tokens=160 consumed max_tokens=160 budget (finish_reason=length)."},
        "recursive/flint-v1.1:free": {"status": "empty_on_low_budget", "note": "HTTP 200 (cost=0) but finish_reason=length at max_tokens=160 with empty visible text."},
        "z-ai/glm-5.3:free": {"status": "rate_limited", "note": "Returned HTTP 429 during bounded probe."},
        "google/gemma-4-26b-a4b-it:free": {"status": "rate_limited", "note": "Previously returned RATE_LIMITED during free-tier probe."},
    }

    # --- Voice Subsystem Endpoints (v1.0.0 voice integration candidate) ---

    @app.get("/api/voice/status", dependencies=[Depends(require_auth)])
    async def voice_status_endpoint() -> dict[str, Any]:
        return await asyncio.to_thread(voice_svc.status)

    @app.post("/api/voice/transcribe", dependencies=[Depends(require_auth)])
    async def voice_transcribe_endpoint(body: VoiceTranscribeBody) -> JSONResponse:
        try:
            raw_bytes = base64.b64decode(body.audio_base64, validate=True)
        except Exception:
            return JSONResponse(status_code=400, content={"ok": False, "error_code": "INVALID_BASE64", "message": "Invalid audio base64."})
        out = await voice_svc.transcribe_audio(
            audio_bytes=raw_bytes,
            stt_provider_id=body.stt_provider_id,
            language_hint=body.language_hint,
            privacy_mode=body.privacy_mode,
            explicit_audio_consent=body.explicit_audio_consent,
            one_shot_private_approval=body.one_shot_private_approval,
        )
        return JSONResponse(status_code=200, content=out)

    @app.post("/api/voice/speak", dependencies=[Depends(require_auth)])
    async def voice_speak_endpoint(body: VoiceSpeakBody) -> JSONResponse:
        out = await voice_svc.synthesize_speech(
            text=body.text,
            tts_provider_id=body.tts_provider_id,
            voice_id=body.voice_id,
            rate=body.rate,
            output_mode=body.output_mode,
            is_voice_command=body.is_voice_command,
            privacy_mode=body.privacy_mode,
            explicit_audio_consent=body.explicit_audio_consent,
            include_audio_base64=True,
        )
        return JSONResponse(status_code=200, content=out)

    @app.post("/api/voice/cancel", dependencies=[Depends(require_auth)])
    async def voice_cancel_endpoint() -> dict[str, Any]:
        return voice_svc.cancel_active()

    # --- Computer-Use & Screen Vision Endpoints (v1.0.0-rc4) ---

    @app.get("/api/computer/status", dependencies=[Depends(require_auth)])
    async def computer_status_endpoint() -> dict[str, Any]:
        m_rows = engine.model_capabilities.list_all(only_verified_free=True)
        return await asyncio.to_thread(computer_svc.status, model_rows=m_rows)

    @app.get("/api/computer/windows", dependencies=[Depends(require_auth)])
    async def computer_windows_endpoint() -> dict[str, Any]:
        wins = await asyncio.to_thread(computer_svc.windows.list_safe_windows)
        return {"count": len(wins), "windows": wins}

    @app.get("/api/computer/windows/{hwnd}/controls", dependencies=[Depends(require_auth)])
    async def computer_window_controls_endpoint(hwnd: int) -> dict[str, Any]:
        return await asyncio.to_thread(computer_svc.windows.enumerate_controls, hwnd)

    @app.get("/api/computer/windows/{hwnd}/a11y", dependencies=[Depends(require_auth)])
    async def computer_window_a11y_endpoint(hwnd: int) -> dict[str, Any]:
        return await asyncio.to_thread(computer_svc.capture.explain_accessibility_tree, hwnd)

    @app.post("/api/computer/window-action", dependencies=[Depends(require_auth)])
    async def computer_window_action_endpoint(body: ComputerWindowActionBody) -> dict[str, Any]:
        return await asyncio.to_thread(computer_svc.windows.window_action, body.hwnd, body.action)

    @app.get("/api/computer/telemetry", dependencies=[Depends(require_auth)])
    async def computer_telemetry_endpoint() -> dict[str, Any]:
        return await asyncio.to_thread(computer_svc.windows.get_system_telemetry_extended)

    @app.post("/api/computer/capture", dependencies=[Depends(require_auth)])
    async def computer_capture_endpoint(body: ComputerCaptureBody) -> dict[str, Any]:
        return await asyncio.to_thread(
            computer_svc.capture.capture_window,
            body.hwnd,
            explicit_window_selected=body.explicit_window_selected,
            one_shot_only=body.one_shot_only,
        )

    @app.post("/api/computer/capture/crop", dependencies=[Depends(require_auth)])
    async def computer_capture_crop_endpoint(body: ComputerCropBody) -> dict[str, Any]:
        return await asyncio.to_thread(
            computer_svc.capture.crop_frame,
            body.frame_id,
            x=body.x,
            y=body.y,
            width=body.width,
            height=body.height,
        )

    @app.post("/api/computer/capture/{frame_id}/discard", dependencies=[Depends(require_auth)])
    async def computer_capture_discard_endpoint(frame_id: str) -> dict[str, Any]:
        return await asyncio.to_thread(computer_svc.capture.discard, frame_id)

    @app.post("/api/computer/pause", dependencies=[Depends(require_auth)])
    async def computer_pause_endpoint() -> dict[str, Any]:
        return computer_svc.pause()

    @app.post("/api/computer/resume", dependencies=[Depends(require_auth)])
    async def computer_resume_endpoint() -> dict[str, Any]:
        return computer_svc.resume()

    @app.post("/api/computer/workflows/run")
    async def computer_workflow_run_endpoint(body: ComputerWorkflowBody, actor: UserIdentity = Depends(require_auth)) -> dict[str, Any]:
        m_rows = engine.model_capabilities.list_all(only_verified_free=True)
        return await asyncio.to_thread(
            computer_svc.run_workflow,
            body.name,
            orchestrator=orchestrator,
            actor=actor,
            model_rows=m_rows,
            marker_text=body.marker_text,
        )

    @app.post("/api/computer/files", dependencies=[Depends(require_auth)])
    async def computer_files_endpoint(body: ComputerFileBody) -> JSONResponse:
        try:
            op = body.op
            if op == "list_dir":
                res = computer_svc.files.list_dir(body.path)
            elif op == "create_folder":
                res = computer_svc.files.create_folder(body.path)
            elif op == "create_file":
                res = computer_svc.files.create_file(body.path, body.content or "", overwrite=body.overwrite)
            elif op == "read_file":
                res = computer_svc.files.read_file(body.path)
            elif op == "append_file":
                res = computer_svc.files.append_file(body.path, body.content or "")
            elif op == "save_as":
                res = computer_svc.files.save_as(body.path, body.target_path or "", overwrite=body.overwrite)
            elif op == "verify_content":
                res = computer_svc.files.verify_content(body.path, body.content or "")
            else:
                res = computer_svc.files.compare_hashes(body.path, body.target_path or "")
            return JSONResponse(status_code=200, content=res)
        except ValueError as exc:
            return JSONResponse(status_code=400, content={"ok": False, "error_code": "PATH_BLOCKED", "message": str(exc)})

    @app.post("/api/computer/cancel", dependencies=[Depends(require_auth)])
    async def computer_cancel_endpoint() -> dict[str, Any]:
        return computer_svc.cancel_all(reason="API_EMERGENCY_STOP")

    @app.get("/api/models/registry", dependencies=[Depends(require_auth)])
    async def models_registry_endpoint() -> dict[str, Any]:
        caps = providers.list_capabilities()
        or_cap = next((c for c in caps if c.get("provider_id") == "openrouter_cloud"), {})
        return {
            "provider_id": "openrouter_cloud",
            "configured_default_model": str(or_cap.get("model") or "liquid/lfm-3-1.7b:free"),
            "recommended_alt_model": "nvidia/nemotron-3.5-lightning:free",
            "privacy_default": "local_only",
            "paid_fallback": False,
            "cooldown_active": bool((or_cap.get("health") or {}).get("cooldown_active")),
            "last_success_at": or_cap.get("last_success_at"),
            "last_latency_ms": or_cap.get("last_latency_ms"),
            "models": engine.model_capabilities.list_all(only_verified_free=True),
        }

    @app.get("/api/providers/free-models", dependencies=[Depends(require_auth)])
    async def providers_free_models(provider_id: str = Query(default="openrouter_cloud")) -> JSONResponse:
        prov = providers.get_provider(provider_id)
        if prov is None:
            return JSONResponse(status_code=404, content={"ok": False, "error_code": "UNKNOWN_PROVIDER"})
        meta_entry = secret_store.read_meta().get(provider_id) or {}
        configured_default = str(meta_entry.get("model") or getattr(prov, "_default_model", "") or "liquid/lfm-3-1.7b:free")
        if not prov.is_configured():
            return JSONResponse(status_code=200, content={"ok": False, "error_code": "MISSING_CREDENTIALS", "configured_default": configured_default, "models": [], "routes": {}})
        try:
            if hasattr(prov, "discover_models_raw"):
                raw_rows = await prov.discover_models_raw(timeout_sec=12.0)  # type: ignore[attr-defined]
            else:
                raw_rows = [{"id": mid, "pricing": {"prompt": "0", "completion": "0"}} for mid in await prov.discover_models(timeout_sec=12.0)]
            eligible = []
            for row in raw_rows:
                info = classify_free_model(row, live_notes=_LIVE_FREE_MODEL_NOTES)
                if info is not None:
                    eligible.append(info)
            rec = recommend_free_routes(eligible, configured_default=configured_default)
            return JSONResponse(status_code=200, content={"ok": True, "provider_id": provider_id, "eligible_count": len(eligible), **rec})
        except ProviderError as exc:
            return JSONResponse(status_code=200, content={"ok": False, "provider_id": provider_id, "error_code": exc.code.value, "message": exc.message, "configured_default": configured_default, "models": [], "routes": {}})

    @app.get("/api/capabilities/dashboard", dependencies=[Depends(require_auth)])
    async def capabilities_dashboard() -> dict[str, Any]:
        caps = providers.list_capabilities()
        live_ok = [c for c in caps if c.get("source_kind") == "live_cloud" and c.get("configured") and c.get("last_success_at")]
        live_cfg = [c for c in caps if c.get("source_kind") == "live_cloud" and c.get("configured")]
        qa_fix = [c for c in caps if c.get("source_kind") != "live_cloud"]
        devs = await asyncio.to_thread(devices.list_devices)
        pc_online = any(d.device_class == TargetDevice.PC and d.connection_state().value == "online" for d in devs)
        tg_st = telegram.status()
        hermes_inst = bool(HermesAdapter().detect_installation().get("installed"))
        openclaw_inst = bool(OpenClawAdapter(native_telegram_active=bool(tg_st.get("polling_active"))).detect_installation().get("installed"))

        stt_ready_label = "READY" if any(r.get("readiness") == "READY_VERIFIED" for r in voice_svc.registry.list_stt_statuses()) else "BLOCKED"
        rows = [
            {
                "id": "cloud_ai",
                "name": "Cloud AI Providers",
                "status": "Live verified" if live_ok else ("Configured" if live_cfg else ("Partially working" if qa_fix else "Blocked")),
                "evidence_level": "LIVE_API" if live_ok else ("CONFIGURED" if live_cfg else ("QA_FIXTURE" if qa_fix else "BLOCKED")),
                "detail": (
                    f"{len(live_ok)} live verified"
                    if live_ok
                    else (
                        f"{len(live_cfg)} key(s) present (unverified/invalid); {len(qa_fix)} QA fixture(s)"
                        if (live_cfg or qa_fix)
                        else "No valid free-tier key configured."
                    )
                ),
            },
            {"id": "chat", "name": "Conversational Engine", "status": "Locally tested", "evidence_level": "LIVE_E2E", "detail": "SOUL + deterministic routing + multilingual follow-ups + SSE stream."},
            {"id": "memory", "name": "Scoped SQLite Memory", "status": "Locally tested", "evidence_level": "LIVE_E2E", "detail": "FTS5 + Preferences + Project memory surviving backend restarts."},
            {"id": "documents", "name": "Document Q&A (7 formats)", "status": "Locally tested", "evidence_level": "LIVE_E2E", "detail": "TXT/MD/CSV/JSON/PDF/DOCX/XLSX embedded text + conflict flags (no OCR)."},
            {"id": "desktop_control", "name": "Safe Windows Desktop Control", "status": "Live verified", "evidence_level": "LIVE_E2E", "detail": "Verified Calc/Notepad + real external Win32 UIA QA Editor."},
            {"id": "device_mesh", "name": "Multi-Device Mesh (PC/Laptop)", "status": "Live verified" if pc_online else "Partially working", "evidence_level": "LIVE_E2E" if pc_online else "ISOLATED_TEST", "detail": "Laptop online; RAJ PC offline (zero silent fallback)." if not pc_online else "RAJ PC + Laptop online."},
            {"id": "voice", "name": "Voice (STT / TTS / Cloning)", "status": "Partially working", "evidence_level": "LIVE_E2E", "detail": f"Windows SAPI OS-native TTS ready (en-US; Hindi pack unavailable); STT={stt_ready_label}; wake-word disabled; cloning ON HOLD."},
            {"id": "vision", "name": "Private Camera / Screen Vision", "status": "Blocked", "evidence_level": "POLICY_LOCK", "detail": "Private camera OFF; no silent screen uploads."},
            {"id": "telegram", "name": "Telegram Channel", "status": "Implemented" if not tg_st.get("polling_active") else "Live verified", "evidence_level": "MOCKED", "detail": f"state={tg_st.get('state', 'disabled')}, polling={bool(tg_st.get('polling_active'))}."},
            {"id": "external_adapters", "name": "External Agent Adapters", "status": "Partially working" if (hermes_inst or openclaw_inst) else "Not installed", "evidence_level": "STATIC_ONLY", "detail": f"hermes={hermes_inst}, openclaw={openclaw_inst} (adapter boundaries ready)."},
            {"id": "avatar_3d", "name": "Original 3D Robot Renderer", "status": "Live verified", "evidence_level": "LIVE_E2E", "detail": "Three.js 0.188.0 refined procedural robot (persistent WebGL canvas) + 2D Orb fallback."},
            {"id": "desktop_companion", "name": "Floating Desktop Companion", "status": "Live verified", "evidence_level": "LIVE_E2E", "detail": "Frameless mini-robot, quick command, bounds clamp, click-through recovery."},
        ]
        return {
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "capabilities": rows,
        }

    # --- Authenticated Scoped WebSocket ---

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
