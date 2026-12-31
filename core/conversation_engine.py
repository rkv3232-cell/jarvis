"""Intelligent Conversation Engine tying together SOUL, IntentRouter, Memory, Doc Q&A, Orchestrator & Cloud Providers."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Optional

from core.context_manager import ContextManager
from core.contracts import IncomingCommand, TargetDevice, UserIdentity
from core.intent_router import RouteCategory, route_user_message
from core.orchestrator import CommandOrchestrator
from core.response_formatter import format_response
from documents.document_qa import answer_document_question
from documents.extractor import extract_document
from documents.validator import DocumentValidationError
from memory.app_memory import AppMemoryStore
from memory.conversation_store import ConversationStore
from memory.preference_store import PreferenceStore
from memory.project_memory import ProjectMemoryStore
from memory.retrieval import UnifiedMemoryRetriever
from memory.session_store import SessionStore
from providers.base import ProviderError, ProviderRequest
from providers.provider_registry import ProviderRegistry

_LANG_PREF_RE = re.compile(r"(?i)\b(hinglish|hindi|english)\b")


class ConversationEngine:
    """Memory-aware, provenance-preserving conversational engine for JARVIS v0.3.0."""

    def __init__(
        self,
        *,
        repo_root: Path,
        orchestrator: CommandOrchestrator,
        conversations: ConversationStore,
        sessions: SessionStore,
        preferences: PreferenceStore,
        projects: ProjectMemoryStore,
        app_memory: AppMemoryStore,
        provider_registry: Optional[ProviderRegistry] = None,
        historical_db_path: Optional[Path] = None,
    ) -> None:
        self.repo_root = Path(repo_root)
        self.orchestrator = orchestrator
        self.conversations = conversations
        self.sessions = sessions
        self.preferences = preferences
        self.projects = projects
        self.app_memory = app_memory
        self.context = ContextManager(conversations=conversations, sessions=sessions)
        self.retriever = UnifiedMemoryRetriever(
            app_memory=app_memory,
            preferences=preferences,
            projects=projects,
            conversations=conversations,
            historical_db_path=historical_db_path,
        )
        self.provider_registry = provider_registry
        soul_path = self.repo_root / "config" / "SOUL.md"
        self.soul_prompt = soul_path.read_text(encoding="utf-8")[:2500] if soul_path.exists() else "Address owner as Sir. Never fake success."

    def _capabilities_reply(self) -> str:
        ready_skills = [s.name for s in self.orchestrator.skills.list_statuses() if s.runtime_ready]
        return (
            "Sir, abhi main yeh real kaam kar sakta hoon: "
            "Calculator/Notepad launch (verified), RAM/CPU/Battery/Disk status, "
            "device online check, task list & cancel, scoped memory save/recall, "
            "aur TXT/MD/CSV/JSON/PDF/DOCX/XLSX document Q&A. "
            f"Runtime-ready skills: {', '.join(ready_skills)}. "
            "Cloud chat sirf configured authorized provider keys ke saath active hoga."
        )

    async def process_message(
        self,
        *,
        actor: UserIdentity,
        text: str,
        conversation_id: Optional[str] = None,
        target: TargetDevice = TargetDevice.AUTO,
        request_id: str,
        idempotency_key: Optional[str] = None,
        document_bytes: Optional[bytes] = None,
        document_name: Optional[str] = None,
        allow_cloud_chat: bool = False,
        cloud_route: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        clean_text = (text or "").strip()
        if not clean_text:
            raise ValueError("Message text cannot be empty or whitespace-only.")

        cid = self.conversations.ensure_conversation(actor_ref=actor.actor_ref, conversation_id=conversation_id)
        self.conversations.append_message(
            actor_ref=actor.actor_ref,
            conversation_id=cid,
            role="user",
            content=clean_text,
            provenance="current_request",
        )

        route = route_user_message(clean_text, has_document=(document_bytes is not None))
        provenance = "jarvis_core"
        data: dict[str, Any] = {}
        task_dict: Optional[dict[str, Any]] = None
        ok = True

        # 1. Explicit document Q&A
        if document_bytes is not None and document_name:
            try:
                doc = extract_document(document_name, document_bytes)
                qa = answer_document_question(doc, clean_text)
                reply = format_response(
                    f"Sir, document '{doc.filename}' se answer: {qa['answer']}"
                    + (" [Note: document mein suspicious prompt-injection text tha, ignore kiya gaya.]" if qa.get("injection_detected") else ""),
                    single_word=route.single_word_requested,
                    short_summary=route.is_short_summary,
                )
                data = qa
                provenance = "document_content"
                ok = bool(qa.get("ok"))
            except DocumentValidationError as exc:
                reply = f"Sir, document reject hua ({exc.code}): {exc.message}"
                data = {"error_code": exc.code}
                provenance = "document_validator"
                ok = False

        # 2. Previous utterance recall ("Maine abhi kya bola tha?")
        elif route.is_previous_utterance:
            prev = self.context.get_previous_user_message(actor_ref=actor.actor_ref, conversation_id=cid)
            if prev:
                reply = format_response(
                    f"Sir, aapne abhi kaha tha: \"{prev['content']}\"",
                    single_word=route.single_word_requested,
                )
                provenance = "conversation_history"
            else:
                reply = "Sir, is conversation mein koi pichhla message record nahi mila."
                provenance = "conversation_history"

        # 3. Explicit memory save ("Yaad rakhna mujhe Hinglish mein jawab chahiye")
        elif route.is_memory_save:
            lang_m = _LANG_PREF_RE.search(clean_text)
            if lang_m:
                lang_val = lang_m.group(1).capitalize()
                saved = self.preferences.set_preference(
                    actor_ref=actor.actor_ref,
                    pref_key="language",
                    pref_value=lang_val,
                )
                reply = f"Sir, yaad rakh liya — aapki language preference ab '{lang_val}' saved hai."
                data = saved
                provenance = "memory_preference"
            else:
                saved = self.app_memory.write(scope=actor.actor_ref, key="user_fact", content=clean_text)
                reply = "Sir, yeh fact aapki scoped memory mein safely save kar liya hai."
                data = saved
                provenance = "memory_fact"

        # 4. Explicit memory recall
        elif route.is_memory_recall:
            low = clean_text.casefold()
            if "language" in low or "preference" in low:
                pref = self.preferences.get_preference(actor_ref=actor.actor_ref, pref_key="language")
                if pref:
                    reply = format_response(
                        f"Sir, memory ke hisaab se aapki language preference '{pref['pref_value']}' hai.",
                        single_word=route.single_word_requested,
                    )
                    data = pref
                    provenance = "memory_preference"
                else:
                    reply = "Sir, abhi koi language preference saved nahi hai."
                    provenance = "memory_preference"
            else:
                hits = self.retriever.retrieve(actor_ref=actor.actor_ref, query=clean_text, limit=5)
                if hits["items"]:
                    top = hits["items"][0]
                    reply = format_response(
                        f"Sir, memory ({top['provenance']}) se mila: {top['content']}",
                        single_word=route.single_word_requested,
                        short_summary=route.is_short_summary,
                    )
                    data = hits
                    provenance = top["provenance"]
                else:
                    reply = "Sir, memory mein iske liye koi matching record nahi mila (guess nahi karunga)."
                    provenance = "memory_fact"

        # 5. Follow-up task continuity: "Ab ise band karo"
        elif route.is_follow_up_close:
            ctx = self.context.get_task_context(actor_ref=actor.actor_ref, session_key=cid)
            last_app = ctx.get("last_target_resource")
            if not last_app:
                reply = "Sir, confirm kijiye kaunsa app band karna hai — recent task context clear nahi hai."
                ok = False
            elif ctx.get("last_app_already_open"):
                reply = f"Sir, '{last_app}' pehle se khula tha, isliye safety ke liye maine usse automatically close nahi kiya."
                ok = False
            else:
                reply = f"Sir, '{last_app}' ko automatically force-close karna abhi safe allowlist mein enabled nahi hai — please manually close kar dijiye ya next phase mein approval handler add hoga."
                ok = False
            provenance = "session_context"

        # 6. Follow-up task continuity: "Pichhla task cancel karo"
        elif route.is_follow_up_cancel_last:
            ctx = self.context.get_task_context(actor_ref=actor.actor_ref, session_key=cid)
            last_tid = ctx.get("last_task_id")
            if not last_tid:
                reply = "Sir, is session mein koi pichhla task ID nahi mila."
                ok = False
            else:
                cmd = IncomingCommand(
                    request_id=request_id,
                    idempotency_key=idempotency_key or request_id,
                    actor=actor,
                    text=f"cancel {last_tid}",
                    requested_target=target,
                )
                out = self.orchestrator.handle_command(cmd)
                reply = out["reply"]
                task_dict = out.get("task")
                ok = bool(out.get("ok"))
                provenance = "task_journal"

        # 7. Deterministic native/device/task actions
        elif route.category in {RouteCategory.NATIVE_ACTION, RouteCategory.DEVICE_STATUS} and route.reason.startswith("deterministic:"):
            cmd = IncomingCommand(
                request_id=request_id,
                idempotency_key=idempotency_key or request_id,
                actor=actor,
                text=clean_text,
                requested_target=target,
            )
            out = self.orchestrator.handle_command(cmd)
            reply = format_response(out["reply"], single_word=route.single_word_requested)
            task_dict = out.get("task")
            data = out.get("data") or {}
            ok = bool(out.get("ok"))
            provenance = "verified_tool" if ok else "task_controller"
            if task_dict:
                self.context.record_task_context(
                    actor_ref=actor.actor_ref,
                    session_key=cid,
                    task_id=task_dict["task_id"],
                    action=task_dict["action"],
                    target_resource=task_dict.get("target_resource") or "",
                    device_id=task_dict.get("resolved_device_id"),
                    already_open=bool(data.get("already_open")),
                    state=task_dict["state"],
                )

        # 8. Capabilities intro
        elif route.reason == "capabilities_chat":
            reply = format_response(self._capabilities_reply(), single_word=route.single_word_requested)
            provenance = "jarvis_core"

        # 9. Honest capability boundaries for deferred tool categories when cloud chat is not opted in
        elif route.category in {RouteCategory.BROWSER, RouteCategory.COMPUTER_USE, RouteCategory.SCHEDULE, RouteCategory.RESEARCH, RouteCategory.CODING} and not (allow_cloud_chat and self.provider_registry is not None and cloud_route):
            reply = (
                f"Sir, '{route.category.value}' category ke liye direct live chat tool dispatch "
                "yahan wired nahi hai (no fake execution). Approved endpoints/MCP tools use karein."
            )
            ok = False
            provenance = "capability_boundary"

        # 10. Optional authorized Cloud AI conversation (only when explicitly enabled!)
        elif allow_cloud_chat and self.provider_registry is not None and cloud_route:
            prior = self.conversations.get_messages(actor_ref=actor.actor_ref, conversation_id=cid, limit=8)
            history_msgs = [
                {"role": ("assistant" if m["role"] == "assistant" else "user"), "content": m["content"]}
                for m in prior
                if m.get("content")
            ]
            if not history_msgs or history_msgs[-1]["content"] != clean_text:
                history_msgs.append({"role": "user", "content": clean_text})
            req = ProviderRequest(
                messages=history_msgs[-8:],
                system_prompt=self.soul_prompt,
                contains_private_context=False,
            )
            try:
                resp = await self.provider_registry.generate_with_route(cloud_route, req)
                reply = format_response(
                    resp.text,
                    single_word=route.single_word_requested,
                    short_summary=route.is_short_summary,
                )
                provenance = "model_generated"
                data = {"provider_id": resp.provider_id, "model": resp.model}
            except ProviderError as exc:
                reply = f"Sir, cloud provider available nahi hai ({exc.code.value}). {exc.message}"
                ok = False
                provenance = "provider_error"
                data = exc.to_dict()
        else:
            reply = (
                "Sir, yeh request abhi deterministic commands se match nahi hui "
                "(aur live cloud AI fallback disabled/unconfigured hai). "
                "Type '/help' ya poochhein: 'Jarvis tum kya kar sakte ho?'"
            )
            ok = False
            provenance = "jarvis_core"

        self.conversations.append_message(
            actor_ref=actor.actor_ref,
            conversation_id=cid,
            role="assistant",
            content=reply,
            provenance=provenance,
        )
        return {
            "ok": ok,
            "conversation_id": cid,
            "route": route.category.value,
            "route_reason": route.reason,
            "reply": reply,
            "provenance": provenance,
            "task": task_dict,
            "data": data,
        }
