"""Pluggable owner-only Telegram channel adapter routing strictly through JARVIS Core."""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any, Optional

from channels.telegram.attachment_handler import handle_telegram_document
from channels.telegram.authorization import TelegramAuthConfig, authorize_telegram_update
from channels.telegram.command_router import parse_slash_command, render_help_text
from channels.telegram.message_formatter import quick_inline_menu, split_telegram_message
from channels.telegram.progress import format_task_result_message
from channels.telegram.receiver import TelegramOffsetStore
from channels.telegram.status_store import ReceiverLifecycleState, TelegramStatusStore
from core.contracts import ChannelType, TargetDevice, UserIdentity
from core.conversation_engine import ConversationEngine
from core.task_journal import DurableTaskState


class TelegramChannelAdapter:
    """Single-receiver Telegram adapter (replaceable later by Hermes/OpenClaw)."""

    def __init__(
        self,
        *,
        engine: ConversationEngine,
        auth: TelegramAuthConfig,
        offset_store: TelegramOffsetStore,
        stale_update_sec: int = 300,
        explicit_save_dir: Optional[Path] = None,
        status_store: Optional[TelegramStatusStore] = None,
        core_version: str = "0.5.1",
    ) -> None:
        self.engine = engine
        self.auth = auth
        self.offsets = offset_store
        self.status_store = status_store
        self.stale_update_sec = stale_update_sec
        self.explicit_save_dir = explicit_save_dir
        self.core_version = core_version
        self._target_by_chat: dict[str, TargetDevice] = {}

    def status(self) -> dict[str, Any]:
        tok_ok = bool(os.environ.get("TELEGRAM_BOT_TOKEN", "").strip())
        allow_ok = self.auth.is_configured()
        if self.status_store is not None:
            snap = self.status_store.snapshot(token_configured=tok_ok, allowlist_configured=allow_ok)
        else:
            state = ReceiverLifecycleState.CONFIGURED if (tok_ok and allow_ok) else ReceiverLifecycleState.DISABLED
            snap = {
                "state": state.value,
                "polling_active": False,
                "pid": None,
                "last_poll_age_sec": None,
                "last_error_code": None,
                "updates_processed": 0,
            }
        return {
            "channel": "telegram",
            "token_configured": tok_ok,
            "owner_allowlist_configured": allow_ok,
            "last_offset": self.offsets.get_last_offset(),
            **snap,
        }

    async def handle_update(
        self,
        update: dict[str, Any],
        *,
        document_bytes: Optional[bytes] = None,
        document_name: Optional[str] = None,
        now_unix: Optional[int] = None,
    ) -> dict[str, Any]:
        """Process one Telegram update safely through Core auth/dedup/orchestrator."""
        update_id = update.get("update_id")
        if update_id is None:
            return {"ok": False, "error_code": "MISSING_UPDATE_ID", "messages": []}

        # 1. Fail-closed owner authorization BEFORE processing or claiming offset
        allowed, auth_code, actor_ref = authorize_telegram_update(update, self.auth)
        if not allowed or actor_ref is None:
            return {"ok": False, "error_code": auth_code, "messages": []}

        # 2. Persistent deduplication across restarts
        if not self.offsets.claim_update(int(update_id)):
            return {"ok": True, "duplicate": True, "error_code": "DUPLICATE_UPDATE", "messages": []}

        msg = update.get("message") or update.get("edited_message") or {}
        chat_id = str((msg.get("chat") or {}).get("id", ""))
        msg_date = msg.get("date")
        now_ts = int(now_unix if now_unix is not None else time.time())
        if isinstance(msg_date, (int, float)) and (now_ts - int(msg_date)) > self.stale_update_sec:
            return {
                "ok": False,
                "error_code": "STALE_UPDATE_EXPIRED",
                "messages": split_telegram_message("Sir, yeh Telegram command stale/expired thi isliye execute nahi ki gayi."),
            }

        actor = UserIdentity(
            actor_ref=actor_ref,
            channel=ChannelType.TELEGRAM,
            authenticated=True,
            is_owner=True,
            chat_ref=chat_id,
        )
        default_target = self._target_by_chat.get(chat_id, TargetDevice.PC)
        caption = str(msg.get("caption") or "").strip()
        text = str(msg.get("text") or "").strip()

        # 3. Document attachment path (Q&A default; no auto-save/print!)
        if document_bytes is not None and document_name:
            res = handle_telegram_document(
                filename=document_name,
                raw_bytes=document_bytes,
                caption=caption,
                explicit_save_dir=self.explicit_save_dir,
            )
            return {"ok": res["ok"], "mode": res["mode"], "data": res, "messages": split_telegram_message(res["reply"])}

        # 4. Deterministic slash commands (fixes B05 permanently!)
        parsed = parse_slash_command(text)
        if parsed is not None:
            if not parsed.supported:
                return {
                    "ok": False,
                    "error_code": "UNKNOWN_COMMAND",
                    "messages": split_telegram_message(
                        f"Sir, command '{parsed.command}' supported nahi hai.\n\n{render_help_text()}"
                    ),
                }
            if parsed.command == "/help":
                return {"ok": True, "command": "/help", "messages": split_telegram_message(render_help_text()), "reply_markup": quick_inline_menu()}
            if parsed.command == "/start":
                return {
                    "ok": True,
                    "command": "/start",
                    "messages": split_telegram_message(
                        f"Sir, J.A.R.V.I.S. ready hai. Default target: {default_target.value}.\nCommands dekhne ke liye /help bhejein."
                    ),
                    "reply_markup": quick_inline_menu(),
                }
            if parsed.command == "/pc":
                self._target_by_chat[chat_id] = TargetDevice.PC
                return {"ok": True, "command": "/pc", "messages": ["Sir, default target ab RAJ PC hai."]}
            if parsed.command == "/laptop":
                self._target_by_chat[chat_id] = TargetDevice.LAPTOP
                return {"ok": True, "command": "/laptop", "messages": ["Sir, default target ab Laptop hai."]}
            if parsed.command == "/auto":
                self._target_by_chat[chat_id] = TargetDevice.AUTO
                return {"ok": True, "command": "/auto", "messages": ["Sir, default target ab AUTO hai."]}
            if parsed.command == "/version":
                return {"ok": True, "command": "/version", "messages": [f"Sir, JARVIS Core v{self.core_version} (PC-first PRD v1.0)."]}
            if parsed.command == "/devices":
                devs = self.engine.orchestrator.devices.list_devices()
                lines = [f"• {d.display_name} ({d.device_class.value}): {d.connection_state().value}" for d in devs]
                return {"ok": True, "command": "/devices", "messages": split_telegram_message("Devices:\n" + ("\n".join(lines) if lines else "Koi device registered nahi."))}
            if parsed.command in {"/status", "/health"}:
                data, _ = self.engine.orchestrator.skills.execute_skill("system-doctor")
                ram = data["telemetry"]["ram"]
                cpu = data["telemetry"]["cpu"]
                return {
                    "ok": True,
                    "command": parsed.command,
                    "messages": [f"Sir, Core healthy hai. Target: {default_target.value}. CPU {cpu['cpu_percent']}%, RAM {ram['ram_percent']}%."],
                }
            if parsed.command == "/tasks":
                tasks = self.engine.orchestrator.journal.list_tasks(actor_ref=actor.actor_ref, limit=10)
                if not tasks:
                    return {"ok": True, "command": "/tasks", "messages": ["Sir, koi task record nahi mila."]}
                lines = [f"• {t.task_id} [{t.state.value}] {t.action}" for t in tasks]
                return {"ok": True, "command": "/tasks", "messages": split_telegram_message("Tasks:\n" + "\n".join(lines))}
            if parsed.command == "/cancel":
                tid = parsed.args.strip()
                if not tid:
                    return {"ok": False, "command": "/cancel", "messages": ["Sir, usage: /cancel task-xxxxxxxxxxxx"]}
                t = self.engine.orchestrator.journal.get_task(tid)
                if t is None or t.actor_ref != actor.actor_ref:
                    return {"ok": False, "command": "/cancel", "messages": [f"Sir, task '{tid}' nahi mila."]}
                updated = self.engine.orchestrator.journal.request_cancel(tid)
                return {"ok": True, "command": "/cancel", "messages": [f"Sir, task '{tid}' ab '{updated.state.value}' hai."]}
            if parsed.command == "/stop":
                active = [
                    t for t in self.engine.orchestrator.journal.list_tasks(actor_ref=actor.actor_ref, limit=50)
                    if t.state in {DurableTaskState.RECEIVED, DurableTaskState.READY, DurableTaskState.RUNNING, DurableTaskState.WAITING_FOR_DEVICE, DurableTaskState.AWAITING_APPROVAL}
                ]
                for t in active:
                    self.engine.orchestrator.journal.request_cancel(t.task_id)
                return {"ok": True, "command": "/stop", "messages": [f"Sir, emergency stop complete — {len(active)} active task(s) cancelled."]}
            if parsed.command == "/skills":
                sts = self.engine.orchestrator.skills.list_statuses()
                bound = [s.name for s in sts if s.handler_registered]
                full_ready = sum(1 for s in sts if s.full_capability_ready)
                return {
                    "ok": True,
                    "command": "/skills",
                    "messages": [f"Skills: {len(bound)}/{len(sts)} registered, {full_ready}/{len(sts)} full-capability ready ({', '.join(bound)})."],
                }
            if parsed.command == "/providers":
                if self.engine.provider_registry is None:
                    return {"ok": True, "command": "/providers", "messages": ["Sir, cloud providers unconfigured hain (local deterministic mode)."]}
                caps = self.engine.provider_registry.list_capabilities()
                lines = [f"• {c['provider_id']}: configured={c['configured']}, model={c['model_configured']}" for c in caps]
                return {"ok": True, "command": "/providers", "messages": split_telegram_message("Providers:\n" + "\n".join(lines))}
            if parsed.command == "/memory":
                if not parsed.args:
                    prefs = self.engine.preferences.list_preferences(actor_ref=actor.actor_ref)
                    return {"ok": True, "command": "/memory", "messages": [f"Saved preferences: {len(prefs)}. Search ke liye `/memory <keyword>` bhejein."]}
                res = self.engine.retriever.retrieve(actor_ref=actor.actor_ref, query=parsed.args, limit=3)
                lines = [f"• [{i['provenance']}] {i['content']}" for i in res["items"]]
                return {"ok": True, "command": "/memory", "messages": split_telegram_message("\n".join(lines) if lines else "Sir, koi matching memory nahi mili.")}

        # 5. Free-form text routes through central ConversationEngine (NO shortcut!)
        out = await self.engine.process_message(
            actor=actor,
            text=text,
            conversation_id=f"tg-chat-{chat_id}",
            target=default_target,
            request_id=f"tg-{update_id}",
            idempotency_key=f"tg-{update_id}",
        )
        task = out.get("task") or {}
        formatted = format_task_result_message(
            task_id=task.get("task_id"),
            state=task.get("state"),
            reply=out["reply"],
        )
        return {
            "ok": bool(out.get("ok")),
            "route": out.get("route"),
            "task": task or None,
            "messages": split_telegram_message(formatted),
        }
