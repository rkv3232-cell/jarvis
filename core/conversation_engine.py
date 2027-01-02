"""Intelligent Conversation Engine tying together SOUL, IntentRouter, Memory, Doc Q&A, Orchestrator & Cloud Providers."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any, AsyncIterator, Optional

from core.cloud_privacy import (
    PrivacyMode,
    build_outbound_cloud_context,
    resolve_privacy_mode,
)
from core.context_manager import ContextManager
from core.contracts import IncomingCommand, TargetDevice, UserIdentity
from core.intent_router import RouteCategory, route_user_message
from core.orchestrator import CommandOrchestrator
from core.prompt_builder import build_prompt
from core.response_formatter import format_response
from core.verification_policy import validate_completion_evidence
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
from providers.intelligent_router import (
    TaskCategory,
    classify_task_category,
    select_model_for_task,
)
from providers.model_capability_registry import ModelCapabilityRecord, ModelCapabilityRegistry
from providers.provider_registry import ProviderRegistry

_LANG_PREF_RE = re.compile(r"(?i)\b(hinglish|hindi|english)\b")
_NAME_SAVE_RE = re.compile(r"(?i)(?:mera\s+naam|my\s+name\s+is)\s+([A-Za-z\u0900-\u097F][A-Za-z0-9_\u0900-\u097F]{1,40})\b")


def build_default_model_registry() -> ModelCapabilityRegistry:
    """Seed registry strictly with honest v0.9.0 observations (cost=0 verified only)."""
    return ModelCapabilityRegistry(
        [
            ModelCapabilityRecord(
                model_id="liquid/lfm-3-1.7b:free",
                display_name="LiquidAI: LFM3-1.7B (free)",
                pricing_eligibility="verified_free",
                context_length=262144,
                input_modalities=["text"],
                streaming_supported=True,
                tool_calling_supported=True,
                structured_output_supported=True,
                reasoning_model=True,
                max_completion_tokens=8192,
                lifecycle_stage="live_verified",
                observed_latency_ms=760.5,
                rate_limit_hits=1,
                reliability_note="Owner default. Passed P1 (2476ms, cost=0) & streaming; reasoning consumed max_tokens on JSON P2.",
                last_verified_at="2027-01-01T16:30:00+00:00",
                score_100=68.0,
                categories=["general", "hinglish", "coding"],
            ),
            ModelCapabilityRecord(
                model_id="nvidia/nemotron-3.5-lightning:free",
                display_name="NVIDIA: Nemotron 3.5 Lightning (free)",
                pricing_eligibility="verified_free",
                context_length=1000000,
                input_modalities=["text"],
                streaming_supported=True,
                tool_calling_supported=True,
                structured_output_supported=False,
                reasoning_model=True,
                max_completion_tokens=65536,
                lifecycle_stage="live_verified",
                observed_latency_ms=863.1,
                rate_limit_hits=0,
                reliability_note="Strongest tested alternative WITH reasoning disabled (P1 863ms, P2 JSON 1930ms, cost=0).",
                last_verified_at="2027-01-01T16:33:00+00:00",
                score_100=87.0,
                categories=["general", "hinglish", "reasoning", "coding", "summarization"],
            ),
            ModelCapabilityRecord(
                model_id="prime-intellect/intellect-4:free",
                display_name="Prime Intellect: INTELLECT-4 (free)",
                pricing_eligibility="verified_free",
                context_length=1048576,
                input_modalities=["text"],
                streaming_supported=True,
                tool_calling_supported=True,
                structured_output_supported=True,
                reasoning_model=True,
                max_completion_tokens=131072,
                lifecycle_stage="tested",
                observed_latency_ms=3993.6,
                rate_limit_hits=0,
                reliability_note="HTTP 200 but reasoning_tokens=768 exhausted default budget.",
                last_verified_at="2027-01-01T16:30:00+00:00",
                categories=["general", "reasoning", "coding", "summarization"],
            ),
            ModelCapabilityRecord(
                model_id="google/gemma-4-31b-it:free",
                display_name="Google: Gemma 4 31B (free)",
                pricing_eligibility="verified_free",
                context_length=262144,
                input_modalities=["text", "image", "video"],
                streaming_supported=True,
                tool_calling_supported=True,
                structured_output_supported=True,
                reasoning_model=True,
                max_completion_tokens=32768,
                lifecycle_stage="tested",
                observed_latency_ms=261.2,
                rate_limit_hits=1,
                reliability_note="HTTP 429 RATE_LIMITED on bounded probe (not retried).",
                last_verified_at="2027-01-01T16:30:00+00:00",
                categories=["general", "hinglish", "reasoning", "summarization"],
            ),
            ModelCapabilityRecord(
                model_id="particle-ai/particle-1:free",
                display_name="Particle AI: Particle-1 (free)",
                pricing_eligibility="verified_free",
                context_length=1048576,
                input_modalities=["text", "image"],
                streaming_supported=True,
                tool_calling_supported=True,
                structured_output_supported=True,
                reasoning_model=True,
                max_completion_tokens=943718,
                lifecycle_stage="tested",
                observed_latency_ms=355.0,
                rate_limit_hits=1,
                reliability_note="HTTP 429 (Retry-After: 1) on bounded probe (not retried).",
                last_verified_at="2027-01-01T16:30:00+00:00",
                categories=["general", "summarization"],
            ),
            ModelCapabilityRecord(
                model_id="scaledown/toolcall:free",
                display_name="ScaleDown: Toolcall (free)",
                pricing_eligibility="verified_free",
                context_length=1000000,
                input_modalities=["text"],
                streaming_supported=True,
                tool_calling_supported=True,
                structured_output_supported=False,
                reasoning_model=False,
                max_completion_tokens=900000,
                lifecycle_stage="tested",
                observed_latency_ms=187.6,
                rate_limit_hits=0,
                reliability_note="HTTP 400 on chat prompt probe (toolcall-specialized endpoint).",
                last_verified_at="2027-01-01T16:32:00+00:00",
                categories=["coding"],
            ),
            ModelCapabilityRecord(
                model_id="z-ai/glm-5.3:free",
                display_name="Z.ai: GLM 5.3 (free)",
                pricing_eligibility="verified_free",
                context_length=1048576,
                input_modalities=["text"],
                streaming_supported=True,
                tool_calling_supported=True,
                structured_output_supported=True,
                reasoning_model=True,
                max_completion_tokens=943718,
                lifecycle_stage="tested",
                observed_latency_ms=770.5,
                rate_limit_hits=1,
                reliability_note="HTTP 429 RATE_LIMITED on v0.8.0 probe.",
                categories=["general", "hinglish", "reasoning", "coding", "summarization"],
            ),
        ]
    )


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
        model_capabilities: Optional[ModelCapabilityRegistry] = None,
        historical_db_path: Optional[Path] = None,
        computer_service: Optional[Any] = None,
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
        self.model_capabilities = model_capabilities or build_default_model_registry()
        self.computer_service = computer_service
        soul_path = self.repo_root / "config" / "SOUL.md"
        self.soul_prompt = soul_path.read_text(encoding="utf-8")[:2600] if soul_path.exists() else "Use crisp natural Roman Hinglish. Never fake success."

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
        privacy_mode: Optional[str] = None,
        include_safe_history: bool = False,
        explicit_outbound_approval: bool = False,
        manual_model: Optional[str] = None,
        cloud_route: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        clean_text = (text or "").strip()
        if not clean_text:
            raise ValueError("Message text cannot be empty or whitespace-only.")

        eff_privacy = resolve_privacy_mode(privacy_mode, allow_cloud_chat=allow_cloud_chat)
        cloud_allowed = eff_privacy != PrivacyMode.LOCAL_ONLY
        cid = self.conversations.ensure_conversation(actor_ref=actor.actor_ref, conversation_id=conversation_id)
        user_prov = "private_session" if eff_privacy == PrivacyMode.PRIVATE_SESSION else ("current_request_cloud" if eff_privacy == PrivacyMode.CLOUD_CHAT else "current_request")
        self.conversations.append_message(
            actor_ref=actor.actor_ref,
            conversation_id=cid,
            role="user",
            content=clean_text,
            provenance=user_prov,
        )

        route = route_user_message(clean_text, has_document=(document_bytes is not None))
        task_cat = classify_task_category(clean_text, route_category=route.category.value, has_document=(document_bytes is not None))
        provenance = "jarvis_core"
        data: dict[str, Any] = {}
        task_dict: Optional[dict[str, Any]] = None
        privacy_audit: dict[str, Any] = {"privacy_mode": eff_privacy.value, "allowed": False, "sent_message_count": 0, "excluded_sources": []}
        routing_info: dict[str, Any] = {"category": task_cat.value, "mode": "local", "is_auto": True, "reason": "Handled deterministically locally."}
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

        # 2.5 Name recall ("Maine abhi apna naam kya bataya?")
        elif route.is_name_recall:
            pref = self.preferences.get_preference(actor_ref=actor.actor_ref, pref_key="user_name")
            if pref:
                reply = format_response(
                    f"Sir, aapne apna naam '{pref['pref_value']}' bataya tha.",
                    single_word=route.single_word_requested,
                )
                data = pref
                provenance = "memory_preference"
            else:
                reply = "Sir, abhi aapka naam memory mein saved nahi hai (guess nahi karunga)."
                provenance = "memory_preference"

        # 2.6 Last task honest status ("Previous task ka status kya hai?")
        elif route.is_last_task_status:
            recent = self.orchestrator.journal.list_tasks(actor_ref=actor.actor_ref, limit=1)
            if recent:
                t = recent[0]
                reply = format_response(
                    f"Sir, previous task {t.task_id} ({t.action}) abhi '{t.state.value}' state mein hai."
                    + (f" Verifier: {t.evidence_summary}" if t.evidence_summary else ""),
                    single_word=route.single_word_requested,
                )
                task_dict = t.to_dict()
                provenance = "task_journal"
            else:
                reply = "Sir, koi previous task record nahi mila."
                provenance = "task_journal"

        # 2.7 Honest PC online/offline truth check ("PC offline hai to mujhe sach batao.")
        elif route.is_pc_truth_check:
            devs = self.orchestrator.devices.list_devices()
            pc = next((d for d in devs if d.device_class == TargetDevice.PC), None)
            if pc is None:
                reply = "Sir, sach bataoon to RAJ PC abhi registered nahi hai (offline / unavailable)."
            else:
                st = pc.connection_state().value
                reply = (
                    f"Sir, RAJ PC ({pc.display_name}) abhi '{st}' hai."
                    + (" Main PC commands silently Laptop par nahi chalaunga." if st != "online" else "")
                )
            provenance = "device_registry"

        # 2.8 Shorten previous assistant message cleanly when offline
        elif route.is_shorten_last and not (allow_cloud_chat and self.provider_registry is not None and cloud_route):
            prior_msgs = self.conversations.get_messages(actor_ref=actor.actor_ref, conversation_id=cid, limit=6)
            last_asst = next((m["content"] for m in reversed(prior_msgs) if m["role"] == "assistant"), "")
            if last_asst:
                short = last_asst.split(".")[0].strip() or last_asst[:100].strip()
                reply = format_response(short + ".", single_word=route.single_word_requested, short_summary=True)
                provenance = "conversation_history"
            else:
                reply = "Sir, shorten karne ke liye koi pichhla jawab nahi mila."
                ok = False
                provenance = "conversation_history"

        # 3. Explicit memory save ("Yaad rakhna mujhe Hinglish mein jawab chahiye" / "Mera naam TestUser hai, yaad rakho")
        elif route.is_memory_save:
            name_m = _NAME_SAVE_RE.search(clean_text)
            lang_m = _LANG_PREF_RE.search(clean_text)
            if name_m:
                user_name = name_m.group(1).strip()
                saved = self.preferences.set_preference(
                    actor_ref=actor.actor_ref,
                    pref_key="user_name",
                    pref_value=user_name,
                )
                reply = f"Sir, yaad rakh liya — aapka naam '{user_name}' saved hai."
                data = saved
                provenance = "memory_preference"
            elif lang_m:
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

        # 7.5 Explicit safe natural-language computer-use actions (zero LLM calls!)
        elif self.computer_service is not None and (nl_cu := await asyncio.to_thread(self.computer_service.run_nl_computer_command, clean_text)) is not None:
            reply = format_response(str(nl_cu.get("reply") or ""), single_word=route.single_word_requested)
            ok = bool(nl_cu.get("ok"))
            provenance = str(nl_cu.get("provenance") or "computer_use")
            data = dict(nl_cu.get("data") or {})
            if nl_cu.get("semantic_state"):
                data["semantic_state"] = nl_cu["semantic_state"]

        # 8. Capabilities intro
        elif route.reason == "capabilities_chat":
            reply = format_response(self._capabilities_reply(), single_word=route.single_word_requested)
            provenance = "jarvis_core"

        # 9. Honest capability boundaries for deferred tool categories when cloud chat is not opted in
        elif route.category in {RouteCategory.BROWSER, RouteCategory.COMPUTER_USE, RouteCategory.SCHEDULE, RouteCategory.RESEARCH, RouteCategory.CODING} and not (cloud_allowed and self.provider_registry is not None and cloud_route):
            reply = (
                f"Sir, '{route.category.value}' category ke liye direct live chat tool dispatch "
                "yahan wired nahi hai (no fake execution). Approved endpoints/MCP tools use karein."
            )
            ok = False
            provenance = "capability_boundary"

        # 10. Optional privacy-gated Cloud AI conversation (NEVER auto-enabled or leaking history!)
        elif cloud_allowed and self.provider_registry is not None and cloud_route:
            prior = self.conversations.get_messages(actor_ref=actor.actor_ref, conversation_id=cid, limit=8)
            route_dec = select_model_for_task(
                category=task_cat,
                privacy_mode=eff_privacy,
                registry=self.model_capabilities,
                provider_id=cloud_route[0],
                configured_default_model=getattr(self.provider_registry.get_provider(cloud_route[0]), "_default_model", "") or "liquid/lfm-3-1.7b:free",
                owner_manual_model=manual_model,
            )
            routing_info = route_dec.to_dict()
            decision = build_outbound_cloud_context(
                current_text=clean_text,
                prior_messages=prior,
                privacy_mode=eff_privacy,
                include_safe_history=include_safe_history,
                explicit_outbound_approval=explicit_outbound_approval,
                has_document=(document_bytes is not None),
                target_provider=cloud_route[0],
                target_model=(manual_model or None),
            )
            privacy_audit = decision.to_audit_dict()
            if not decision.allowed:
                reply = decision.block_reason
                ok = False
                provenance = "privacy_block"
                data = {"privacy_audit": privacy_audit, "routing_decision": routing_info}
            else:
                # Model-aware compact prompt preserves mandatory honesty/safety rules while preventing
                # mandatory-reasoning models from exhausting max_tokens on redundant SOUL prose.
                target_model_id = (manual_model.strip() if manual_model else "") or (
                    route_dec.selected_model or getattr(self.provider_registry.get_provider(cloud_route[0]), "_default_model", "") or ""
                )
                built_prompt = build_prompt(
                    category=task_cat,
                    text=clean_text,
                    model_id=target_model_id,
                    single_word=route.single_word_requested,
                    short_summary=route.is_short_summary,
                )
                routing_info["prompt_mode"] = built_prompt.mode
                routing_info["prompt_chars"] = built_prompt.char_count
                routing_info["prefer_buffered"] = built_prompt.prefer_buffered
                req = ProviderRequest(
                    messages=decision.outbound_messages,
                    system_prompt=built_prompt.system_prompt,
                    model=(target_model_id or None),
                    max_tokens=built_prompt.recommended_max_tokens,
                    timeout_sec=25.0,
                    contains_private_context=decision.contains_private_context,
                    disable_reasoning=True,
                    prefer_buffered=built_prompt.prefer_buffered,
                )
                try:
                    resp = await self.provider_registry.generate_with_route(cloud_route, req)
                    reply = format_response(
                        resp.text,
                        single_word=route.single_word_requested,
                        short_summary=route.is_short_summary,
                    )
                    provenance = "model_generated"
                    data = {"provider_id": resp.provider_id, "model": resp.model, "privacy_audit": privacy_audit, "routing_decision": routing_info}
                except ProviderError as exc:
                    reply = f"Cloud provider available nahi hai ({exc.code.value}). {exc.message}"
                    ok = False
                    provenance = "provider_error"
                    data = {**exc.to_dict(), "privacy_audit": privacy_audit, "routing_decision": routing_info}
        else:
            reply = (
                "Sir, yeh request abhi deterministic commands se match nahi hui "
                "(aur live cloud AI fallback disabled/unconfigured hai). "
                "Type '/help' ya poochhein: 'Jarvis tum kya kar sakte ho?'"
            )
            ok = False
            provenance = "jarvis_core"

        # Append semantic_state strictly derived from real evidence — NEVER fake VERIFIED_COMPLETE!
        semantic_state = "RESPONSE_READY"
        source_kind = "local_deterministic"
        if provenance == "document_content":
            semantic_state = "DOCUMENT_ANSWER_READY" if ok else "FAILED"
            source_kind = "document_retrieval"
        elif provenance == "document_validator":
            semantic_state = "FAILED"
            source_kind = "document_retrieval"
        elif provenance == "provider_error":
            semantic_state = "PROVIDER_UNAVAILABLE"
            source_kind = "live_cloud"
        elif provenance == "privacy_block":
            semantic_state = "BLOCKED"
            source_kind = "local_privacy_guard"
        elif provenance == "model_generated":
            semantic_state = "RESPONSE_READY"
            pid_used = str(data.get("provider_id") or "")
            prov_obj = self.provider_registry.get_provider(pid_used) if self.provider_registry else None
            source_kind = str(getattr(prov_obj, "source_kind", "live_cloud")) if prov_obj else "live_cloud"
        elif provenance == "capability_boundary":
            semantic_state = "BLOCKED"
        elif route.is_last_task_status:
            semantic_state = "RESPONSE_READY" if ok else "FAILED"
        elif task_dict is not None:
            tst = str(task_dict.get("state") or "")
            is_verified, _reason = validate_completion_evidence(task_dict)
            if tst == "completed" and is_verified:
                semantic_state = "VERIFIED_COMPLETE"
            elif tst == "completed":
                semantic_state = "UNVERIFIED"
            elif tst == "running":
                semantic_state = "EXECUTING"
            elif tst == "verifying":
                semantic_state = "VERIFYING"
            elif tst == "awaiting_approval":
                semantic_state = "AWAITING_APPROVAL"
            elif tst in {"received", "validating", "planning", "ready", "waiting_for_device"}:
                semantic_state = "TASK_ACCEPTED"
            elif tst == "cancelled":
                semantic_state = "CANCELLED"
            elif tst == "blocked":
                semantic_state = "BLOCKED"
            elif tst == "unverified":
                semantic_state = "UNVERIFIED"
            else:
                semantic_state = "FAILED"
        elif not ok:
            semantic_state = "FAILED"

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
            "semantic_state": semantic_state,
            "source_kind": source_kind,
            "privacy_audit": privacy_audit,
            "routing_decision": routing_info,
            "task": task_dict,
            "data": data,
        }

    async def stream_message(
        self,
        *,
        actor: UserIdentity,
        text: str,
        conversation_id: Optional[str] = None,
        target: TargetDevice = TargetDevice.AUTO,
        request_id: str,
        allow_cloud_chat: bool = False,
        privacy_mode: Optional[str] = None,
        include_safe_history: bool = False,
        explicit_outbound_approval: bool = False,
        manual_model: Optional[str] = None,
        cloud_route: Optional[list[str]] = None,
        cancel_event: Optional[asyncio.Event] = None,
    ) -> AsyncIterator[tuple[str, dict[str, Any]]]:
        """Genuine progressive streaming pipeline with explicit cloud privacy gating."""
        clean_text = (text or "").strip()
        if not clean_text:
            yield ("error", {"code": "EMPTY_MESSAGE", "message": "Message text cannot be empty."})
            return

        eff_privacy = resolve_privacy_mode(privacy_mode, allow_cloud_chat=allow_cloud_chat)
        route = route_user_message(clean_text)
        task_cat = classify_task_category(clean_text, route_category=route.category.value)
        can_stream_cloud = (
            eff_privacy != PrivacyMode.LOCAL_ONLY
            and self.provider_registry is not None
            and bool(cloud_route)
            and route.category in {RouteCategory.CHAT, RouteCategory.UNKNOWN, RouteCategory.CLARIFICATION, RouteCategory.RESEARCH, RouteCategory.CODING}
            and not route.is_previous_utterance
            and not route.is_name_recall
            and not route.is_memory_save
            and not route.is_memory_recall
            and route.reason != "capabilities_chat"
        )

        if not can_stream_cloud:
            res = await self.process_message(
                actor=actor,
                text=clean_text,
                conversation_id=conversation_id,
                target=target,
                request_id=request_id,
                allow_cloud_chat=allow_cloud_chat,
                privacy_mode=eff_privacy.value,
                include_safe_history=include_safe_history,
                explicit_outbound_approval=explicit_outbound_approval,
                manual_model=manual_model,
                cloud_route=cloud_route,
            )
            yield (
                "meta",
                {
                    "conversation_id": res["conversation_id"],
                    "route": res["route"],
                    "provenance": res["provenance"],
                    "semantic_state": res["semantic_state"],
                    "source_kind": res["source_kind"],
                    "privacy_audit": res.get("privacy_audit"),
                    "routing_decision": res.get("routing_decision"),
                    "streaming": False,
                    "buffered": True,
                    "task": res.get("task"),
                },
            )
            yield ("delta", {"text": res["reply"], "buffered": True})
            yield (
                "done",
                {
                    "ok": res["ok"],
                    "conversation_id": res["conversation_id"],
                    "provenance": res["provenance"],
                    "semantic_state": res["semantic_state"],
                    "source_kind": res["source_kind"],
                    "privacy_audit": res.get("privacy_audit"),
                    "routing_decision": res.get("routing_decision"),
                },
            )
            return

        cid = self.conversations.ensure_conversation(actor_ref=actor.actor_ref, conversation_id=conversation_id)
        prior = self.conversations.get_messages(actor_ref=actor.actor_ref, conversation_id=cid, limit=8)
        user_prov = "private_session" if eff_privacy == PrivacyMode.PRIVATE_SESSION else "current_request_cloud"
        self.conversations.append_message(
            actor_ref=actor.actor_ref,
            conversation_id=cid,
            role="user",
            content=clean_text,
            provenance=user_prov,
        )

        route_dec = select_model_for_task(
            category=task_cat,
            privacy_mode=eff_privacy,
            registry=self.model_capabilities,
            provider_id=cloud_route[0],
            configured_default_model=getattr(self.provider_registry.get_provider(cloud_route[0]), "_default_model", "") or "liquid/lfm-3-1.7b:free",
            owner_manual_model=manual_model,
        )
        routing_info = route_dec.to_dict()
        decision = build_outbound_cloud_context(
            current_text=clean_text,
            prior_messages=prior,
            privacy_mode=eff_privacy,
            include_safe_history=include_safe_history,
            explicit_outbound_approval=explicit_outbound_approval,
            target_provider=cloud_route[0],
            target_model=(manual_model or None),
        )
        privacy_audit = decision.to_audit_dict()

        if not decision.allowed:
            self.conversations.append_message(
                actor_ref=actor.actor_ref,
                conversation_id=cid,
                role="assistant",
                content=decision.block_reason,
                provenance="privacy_block",
            )
            yield (
                "meta",
                {
                    "conversation_id": cid,
                    "route": route.category.value,
                    "provenance": "privacy_block",
                    "semantic_state": "BLOCKED",
                    "source_kind": "local_privacy_guard",
                    "privacy_audit": privacy_audit,
                    "routing_decision": routing_info,
                    "streaming": False,
                    "buffered": True,
                },
            )
            yield ("delta", {"text": decision.block_reason, "buffered": True})
            yield (
                "done",
                {
                    "ok": False,
                    "conversation_id": cid,
                    "provenance": "privacy_block",
                    "semantic_state": "BLOCKED",
                    "source_kind": "local_privacy_guard",
                    "privacy_audit": privacy_audit,
                    "routing_decision": routing_info,
                },
            )
            return

        target_model_id = (manual_model.strip() if manual_model else "") or (
            route_dec.selected_model or getattr(self.provider_registry.get_provider(cloud_route[0]), "_default_model", "") or ""
        )
        built_prompt = build_prompt(
            category=task_cat,
            text=clean_text,
            model_id=target_model_id,
            single_word=route.single_word_requested,
            short_summary=route.is_short_summary,
        )
        routing_info["prompt_mode"] = built_prompt.mode
        routing_info["prompt_chars"] = built_prompt.char_count
        routing_info["prefer_buffered"] = built_prompt.prefer_buffered
        ev_cancel = cancel_event or asyncio.Event()
        req = ProviderRequest(
            messages=decision.outbound_messages,
            system_prompt=built_prompt.system_prompt,
            model=(target_model_id or None),
            max_tokens=built_prompt.recommended_max_tokens,
            timeout_sec=25.0,
            contains_private_context=decision.contains_private_context,
            disable_reasoning=True,
            prefer_buffered=built_prompt.prefer_buffered,
            cancel_event=ev_cancel,
        )

        parts: list[str] = []
        persisted = False
        stream_source_kind = "live_cloud"

        try:
            async for ev_type, payload in self.provider_registry.stream_with_route(list(cloud_route or []), req):
                if ev_type == "meta":
                    stream_source_kind = str(payload.get("source_kind") or "live_cloud")
                    yield (
                        "meta",
                        {
                            "conversation_id": cid,
                            "route": route.category.value,
                            "provenance": "model_generated",
                            "semantic_state": "RESPONSE_READY",
                            "privacy_audit": privacy_audit,
                            "routing_decision": routing_info,
                            **payload,
                        },
                    )
                elif ev_type == "delta":
                    chunk_txt = str(payload.get("text", ""))
                    if chunk_txt:
                        parts.append(chunk_txt)
                    yield ("delta", payload)
                elif ev_type == "cancelled":
                    partial = "".join(parts)
                    if partial:
                        self.conversations.append_message(actor_ref=actor.actor_ref, conversation_id=cid, role="assistant", content=partial, provenance="model_partial_cancelled")
                        persisted = True
                    yield ("cancelled", {"conversation_id": cid, "semantic_state": "CANCELLED", **payload})
                    return
                elif ev_type == "error":
                    partial = "".join(parts)
                    if partial:
                        self.conversations.append_message(actor_ref=actor.actor_ref, conversation_id=cid, role="assistant", content=partial, provenance="model_partial_error")
                    else:
                        msg = f"Sir, cloud provider available nahi hai ({payload.get('code', 'ERROR')}). {payload.get('message', '')}".strip()
                        self.conversations.append_message(actor_ref=actor.actor_ref, conversation_id=cid, role="assistant", content=msg, provenance="provider_error")
                    persisted = True
                    yield ("error", {"conversation_id": cid, "semantic_state": "PROVIDER_UNAVAILABLE", "source_kind": stream_source_kind, **payload})
                    return
                elif ev_type == "done":
                    full_text = "".join(parts)
                    if route.single_word_requested and full_text:
                        full_text = full_text.strip().split()[0]
                    self.conversations.append_message(actor_ref=actor.actor_ref, conversation_id=cid, role="assistant", content=full_text, provenance="model_generated")
                    persisted = True
                    yield (
                        "done",
                        {
                            "conversation_id": cid,
                            "provenance": "model_generated",
                            "semantic_state": "RESPONSE_READY",
                            "source_kind": stream_source_kind,
                            **payload,
                        },
                    )
                    return
        finally:
            if not persisted and parts:
                self.conversations.append_message(
                    actor_ref=actor.actor_ref,
                    conversation_id=cid,
                    role="assistant",
                    content="".join(parts),
                    provenance="model_partial_disconnected",
                )
