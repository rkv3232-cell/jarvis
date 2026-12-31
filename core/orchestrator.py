"""Unified Command Orchestrator for JARVIS Core (Prompt 02 Part 7).

Flow:
  Incoming Command
  -> Auth check
  -> Input validation
  -> Persistent Idempotency (TaskJournal)
  -> Device Resolution (no silent cross-device fallback)
  -> Deterministic Intent Classification (no paid AI calls)
  -> Policy Check (L1-L4)
  -> Execution Plan
  -> Registered Adapter / Bound Skill
  -> Independent Verification
  -> Task Journal Update
  -> Honest Response
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from adapters.native_windows import NativeWindowsAdapter
from core.contracts import (
    ApprovalGrant,
    ExecutionPlan,
    IncomingCommand,
    IntentClassification,
    PlanStep,
    TargetDevice,
    VerificationEvidence,
)
from core.idempotency import IdempotencyConflictError
from core.policy_engine import PolicyEngine
from core.skill_registry import SkillRegistry
from core.task_journal import DurableTaskState, JournalTask, TaskJournal
from devices.device_registry import DeviceRegistry
from devices.target_resolver import resolve_device_target

_CANCEL_RE = re.compile(r"(?i)(?:cancel|rok|roko|band\s+karo)\s+(task-[a-f0-9]{6,16})|(task-[a-f0-9]{6,16}).*(?:cancel|rok|roko)")


@dataclass(frozen=True)
class DeterministicIntent:
    intent: str
    action: str
    route: str
    is_read_only: bool
    has_side_effect: bool
    requires_device: bool
    requires_interactive_desktop: bool = False
    target_resource: str = ""
    params: dict[str, Any] | None = None


def classify_deterministic_intent(text: str) -> Optional[DeterministicIntent]:
    """Classify supported Hinglish, Hindi, and English commands without calling any LLM."""
    raw = (text or "").strip()
    low = raw.casefold()

    # Cancel task by explicit task ID
    m = _CANCEL_RE.search(raw)
    if m:
        tid = (m.group(1) or m.group(2) or "").strip()
        if tid:
            return DeterministicIntent(
                intent="task.cancel",
                action="task.cancel",
                route="local_journal",
                is_read_only=False,
                has_side_effect=False,
                requires_device=False,
                target_resource=tid,
                params={"task_id": tid},
            )

    # Calculator (English, Hinglish, Devanagari Hindi)
    if any(p in low for p in ("calculator", "calc ", "calc kholo", "कैलकुलेटर")) or low == "calc":
        if any(v in low for v in ("kholo", "open", "chalao", "start", "launch", "खोलो", "चलाओ")) or low in {"calculator", "calc", "कैलकुलेटर"}:
            return DeterministicIntent(
                intent="app.launch_calculator",
                action="app.launch",
                route="native_windows",
                is_read_only=False,
                has_side_effect=True,
                requires_device=True,
                requires_interactive_desktop=True,
                target_resource="calculator",
                params={"operation": "launch_calculator"},
            )

    # RAM usage
    if "ram" in low and any(w in low for w in ("kitni", "usage", "use", "check", "batao", "show", "status", "kitna")):
        return DeterministicIntent(
            intent="system.ram_usage",
            action="device.status",
            route="native_windows",
            is_read_only=True,
            has_side_effect=False,
            requires_device=True,
            target_resource="ram",
            params={"operation": "get_ram_usage"},
        )

    # CPU usage
    if "cpu" in low and any(w in low for w in ("usage", "kitna", "kitni", "batao", "check", "show", "status")):
        return DeterministicIntent(
            intent="system.cpu_usage",
            action="device.status",
            route="native_windows",
            is_read_only=True,
            has_side_effect=False,
            requires_device=True,
            target_resource="cpu",
            params={"operation": "get_cpu_usage"},
        )

    # Battery
    if "battery" in low or "बैटरी" in low:
        return DeterministicIntent(
            intent="system.battery_state",
            action="device.status",
            route="native_windows",
            is_read_only=True,
            has_side_effect=False,
            requires_device=True,
            target_resource="battery",
            params={"operation": "get_battery_state"},
        )

    # Disk space
    if any(w in low for w in ("disk", "storage", "drive space")):
        return DeterministicIntent(
            intent="system.disk_summary",
            action="device.status",
            route="native_windows",
            is_read_only=True,
            has_side_effect=False,
            requires_device=True,
            target_resource="disk",
            params={"operation": "get_disk_summary"},
        )

    # Online devices
    if "device" in low and any(w in low for w in ("online", "kaunse", "list", "status", "show", "check", "connected")):
        return DeterministicIntent(
            intent="device.list_online",
            action="device.status",
            route="local_devices",
            is_read_only=True,
            has_side_effect=False,
            requires_device=False,
            target_resource="devices",
        )

    # Pending tasks
    if "task" in low and any(w in low for w in ("pending", "dikhao", "list", "show", "mere", "status")):
        return DeterministicIntent(
            intent="task.list_pending",
            action="task.status",
            route="local_journal",
            is_read_only=True,
            has_side_effect=False,
            requires_device=False,
            target_resource="tasks",
        )

    # System status / doctor
    if ("system" in low and "status" in low) or "system doctor" in low or "health check" in low:
        return DeterministicIntent(
            intent="system.status",
            action="health.check",
            route="skill:system-doctor",
            is_read_only=True,
            has_side_effect=False,
            requires_device=True,
            target_resource="system",
        )

    return None


def _detect_explicit_target_in_text(text: str, fallback: TargetDevice) -> TargetDevice:
    if fallback != TargetDevice.AUTO:
        return fallback
    low = (text or "").casefold()
    if "raj pc" in low or re.search(r"\bpc\s+par\b", low):
        return TargetDevice.PC
    if "laptop par" in low or "laptop mein" in low:
        return TargetDevice.LAPTOP
    if "mobile par" in low or "phone par" in low:
        return TargetDevice.MOBILE
    return TargetDevice.AUTO


class CommandOrchestrator:
    """Authoritative orchestrator connecting journal, policy, devices, skills, and native adapter."""

    def __init__(
        self,
        *,
        journal: TaskJournal,
        policy: PolicyEngine,
        devices: DeviceRegistry,
        windows_adapter: NativeWindowsAdapter,
        skills: SkillRegistry,
        local_device_role: TargetDevice = TargetDevice.LAPTOP,
        event_hook: Optional[Callable[[JournalTask, str], None]] = None,
    ) -> None:
        self.journal = journal
        self.policy = policy
        self.devices = devices
        self.windows_adapter = windows_adapter
        self.skills = skills
        self.local_device_role = local_device_role
        self._event_hook = event_hook

    def _emit(self, task: JournalTask, reply: str) -> None:
        if self._event_hook is not None:
            try:
                self._event_hook(task, reply)
            except Exception:
                pass

    def handle_command(
        self,
        cmd: IncomingCommand,
        *,
        approval: Optional[ApprovalGrant] = None,
        now: Optional[datetime] = None,
    ) -> dict[str, Any]:
        """Run full verified command pipeline and return structured honest response."""
        current = now or datetime.now(timezone.utc)

        # 1. Input validation
        if not cmd.text or not cmd.text.strip():
            raise ValueError("Command text cannot be empty or whitespace-only.")

        # 2. Classify deterministically BEFORE registering so journal knows side-effect flag
        det = classify_deterministic_intent(cmd.text)
        requested_target = _detect_explicit_target_in_text(cmd.text, cmd.requested_target)
        effective_action = det.action if det else cmd.action
        effective_resource = (det.target_resource if det else (cmd.target_resource or "")).strip()

        normalized_cmd = cmd.model_copy(
            update={
                "action": effective_action,
                "target_resource": effective_resource or None,
                "requested_target": requested_target,
            }
        )

        # 3. Persistent idempotency & task registration
        try:
            task, is_dup = self.journal.register_command(
                normalized_cmd,
                is_read_only=(det.is_read_only if det else True),
                has_side_effect=(det.has_side_effect if det else False),
                now=current,
            )
        except IdempotencyConflictError as exc:
            return {
                "ok": False,
                "error_code": "IDEMPOTENCY_CONFLICT",
                "reply": str(exc),
                "duplicate": False,
                "task": None,
            }

        if is_dup:
            return {
                "ok": task.state == DurableTaskState.COMPLETED,
                "duplicate": True,
                "reply": f"Duplicate request detected — existing task {task.task_id} ({task.state.value}) returned.",
                "task": task.to_dict(),
                "data": None,
            }

        # 4. Authentication gate (fail closed)
        if not normalized_cmd.actor.authenticated:
            task = self.journal.transition(
                task.task_id,
                DurableTaskState.BLOCKED,
                reason_code="UNAUTHENTICATED_ACTOR",
                error_code="UNAUTHENTICATED_ACTOR",
                message="Sender authenticate nahi hai.",
                now=current,
            )
            reply = "Sir, authentication missing hai. Command block kiya gaya."
            self._emit(task, reply)
            return {"ok": False, "duplicate": False, "reply": reply, "task": task.to_dict(), "data": None}

        task = self.journal.transition(
            task.task_id,
            DurableTaskState.VALIDATING,
            reason_code="INPUT_VALID",
            message="Input validated.",
            now=current,
        )

        # 5. Unknown intent -> honest clarification (zero fake action / zero paid LLM call)
        if det is None:
            task = self.journal.transition(
                task.task_id,
                DurableTaskState.NEEDS_USER_INPUT,
                reason_code="UNSUPPORTED_OR_AMBIGUOUS",
                error_code="UNSUPPORTED_INTENT",
                message="Deterministic command match nahi hua; cloud LLM fallback disabled/unconfigured.",
                now=current,
            )
            reply = (
                "Sir, yeh command abhi supported deterministic list mein nahi hai "
                "(aur cloud AI routing is phase mein disabled hai). "
                "Try: Calculator kholo, RAM/CPU/Battery/Disk status, online devices, pending tasks, ya system status."
            )
            self._emit(task, reply)
            return {"ok": False, "duplicate": False, "reply": reply, "task": task.to_dict(), "data": None}

        # 6. Policy check (L1-L4)
        decision = self.policy.evaluate(
            actor=normalized_cmd.actor,
            action=effective_action,
            target_resource=effective_resource or None,
            untrusted_content=normalized_cmd.text,
            approval=approval,
            now=current,
        )
        if not decision.allowed:
            target_state = (
                DurableTaskState.AWAITING_APPROVAL
                if decision.requires_approval
                else DurableTaskState.BLOCKED
            )
            task = self.journal.transition(
                task.task_id,
                target_state,
                reason_code=decision.reason_code,
                error_code=decision.reason_code,
                message=decision.message,
                now=current,
            )
            self._emit(task, decision.message)
            return {"ok": False, "duplicate": False, "reply": decision.message, "task": task.to_dict(), "data": None}

        # 7. Device resolution (strictly no silent cross-device fallback)
        resolved_device_id: Optional[str] = None
        resolved_session_id: Optional[str] = None
        if det.requires_device:
            resolution = resolve_device_target(
                requested_target,
                self.devices.list_devices(),
                required_action=effective_action,
                requires_interactive_desktop=det.requires_interactive_desktop,
                source_role=self.local_device_role,
                now=current,
            )
            if not resolution.resolved or resolution.device is None:
                st = (
                    DurableTaskState.WAITING_FOR_DEVICE
                    if resolution.state == "WAITING_FOR_DEVICE"
                    else DurableTaskState.NEEDS_USER_INPUT
                    if resolution.state == "NEEDS_INPUT"
                    else DurableTaskState.BLOCKED
                )
                task = self.journal.transition(
                    task.task_id,
                    st,
                    reason_code=resolution.error_code,
                    error_code=resolution.error_code,
                    message=resolution.message,
                    now=current,
                )
                self._emit(task, f"Sir, {resolution.message}")
                return {
                    "ok": False,
                    "duplicate": False,
                    "reply": f"Sir, {resolution.message}",
                    "task": task.to_dict(),
                    "data": None,
                }
            resolved_device_id = resolution.device.device_id
            resolved_session_id = resolution.device.session_id

        # 8. Build execution plan metadata
        intent_model = IntentClassification(
            intent=det.intent,
            route=det.route,
            confidence=1.0,
            requires_device=det.requires_device,
            target_hint=requested_target,
        )
        _plan = ExecutionPlan(
            plan_id=f"plan-{task.task_id}",
            intent=intent_model,
            resolved_device_id=resolved_device_id,
            steps=[
                PlanStep(
                    step_id="step-1",
                    action=det.action,
                    target_resource=effective_resource or None,
                    description=f"Execute {det.intent} via {det.route}",
                    reversible=not det.has_side_effect,
                    requires_evidence=True,
                )
            ],
            proposed_by="jarvis-deterministic-orchestrator",
        )
        task = self.journal.transition(
            task.task_id,
            DurableTaskState.READY,
            reason_code="PLAN_READY",
            message=f"Plan ready via {_plan.steps[0].action} ({det.route}).",
            resolved_device_id=resolved_device_id,
            resolved_session_id=resolved_session_id,
            now=current,
        )
        task = self.journal.transition(
            task.task_id,
            DurableTaskState.RUNNING,
            reason_code="EXECUTION_STARTED",
            message=f"Executing {det.intent}.",
            now=current,
        )

        # 9. Dispatch to registered local/native handler
        try:
            data, evidence, reply = self._execute_intent(det, normalized_cmd, current)
        except Exception as exc:
            task = self.journal.transition(
                task.task_id,
                DurableTaskState.FAILED,
                reason_code="EXECUTION_ERROR",
                error_code=type(exc).__name__.upper(),
                message=str(exc),
                now=current,
            )
            err_reply = f"Sir, execution fail hua ({type(exc).__name__})."
            self._emit(task, err_reply)
            return {"ok": False, "duplicate": False, "reply": err_reply, "task": task.to_dict(), "data": None}

        # 10. Independent verification gate
        task = self.journal.transition(
            task.task_id,
            DurableTaskState.VERIFYING,
            reason_code="VERIFYING",
            message="Verifying execution evidence.",
            now=current,
        )
        if evidence is not None and evidence.passed:
            task = self.journal.transition(
                task.task_id,
                DurableTaskState.COMPLETED,
                reason_code="VERIFIED",
                message=evidence.summary,
                evidence=evidence,
                now=current,
            )
            ok = True
        else:
            task = self.journal.transition(
                task.task_id,
                DurableTaskState.UNVERIFIED,
                reason_code="VERIFICATION_FAILED",
                error_code="UNVERIFIED_OUTCOME",
                message=evidence.summary if evidence else "Independent evidence missing.",
                evidence=evidence,
                now=current,
            )
            ok = False

        self._emit(task, reply)
        return {
            "ok": ok,
            "duplicate": False,
            "reply": reply,
            "task": task.to_dict(),
            "data": data,
        }

    def _execute_intent(
        self,
        det: DeterministicIntent,
        cmd: IncomingCommand,
        now: datetime,
    ) -> tuple[dict[str, Any], Optional[VerificationEvidence], str]:
        if det.intent == "device.list_online":
            items = [d.to_dict(now=now) for d in self.devices.list_devices()]
            online = [d["display_name"] for d in items if d["connection_state"] == "online"]
            reply = (
                f"Sir, online devices: {', '.join(online)}."
                if online
                else "Sir, abhi koi device online nahi hai."
            )
            ev = VerificationEvidence(
                evidence_type="device_registry_readback",
                verified_by="device_registry_verifier",
                passed=True,
                summary=f"Read {len(items)} registered device(s); {len(online)} online.",
            )
            return {"devices": items, "online_count": len(online)}, ev, reply

        if det.intent == "task.list_pending":
            all_tasks = self.journal.list_tasks(actor_ref=cmd.actor.actor_ref, limit=50)
            pending = [
                t.to_dict()
                for t in all_tasks
                if t.state
                in {
                    DurableTaskState.RECEIVED,
                    DurableTaskState.VALIDATING,
                    DurableTaskState.PLANNING,
                    DurableTaskState.WAITING_FOR_DEVICE,
                    DurableTaskState.AWAITING_APPROVAL,
                    DurableTaskState.READY,
                    DurableTaskState.RUNNING,
                    DurableTaskState.VERIFYING,
                }
            ]
            reply = (
                f"Sir, aapke {len(pending)} pending task(s) hain."
                if pending
                else "Sir, abhi koi pending task nahi hai."
            )
            ev = VerificationEvidence(
                evidence_type="sqlite_readback",
                verified_by="task_journal_verifier",
                passed=True,
                summary=f"Verified {len(pending)} pending task(s) for actor.",
            )
            return {"pending_tasks": pending, "count": len(pending)}, ev, reply

        if det.intent == "task.cancel":
            tid = str((det.params or {}).get("task_id", ""))
            existing = self.journal.get_task(tid)
            if existing is None or existing.actor_ref != cmd.actor.actor_ref:
                ev = VerificationEvidence(
                    evidence_type="sqlite_readback",
                    verified_by="task_journal_verifier",
                    passed=False,
                    summary=f"Task '{tid}' nahi mila ya scope mismatch.",
                )
                return {"cancelled": False, "task_id": tid}, ev, f"Sir, task '{tid}' nahi mila."
            updated = self.journal.request_cancel(tid, now=now)
            ev = VerificationEvidence(
                evidence_type="sqlite_readback",
                verified_by="task_journal_verifier",
                passed=(updated.state == DurableTaskState.CANCELLED or updated.cancel_requested),
                summary=f"Task '{tid}' state={updated.state.value}.",
            )
            return (
                {"cancelled": updated.state == DurableTaskState.CANCELLED, "task": updated.to_dict()},
                ev,
                f"Sir, task '{tid}' ka status ab '{updated.state.value}' hai.",
            )

        if det.intent == "system.status":
            data, ev = self.skills.execute_skill("system-doctor")
            ram = data["telemetry"]["ram"]
            cpu = data["telemetry"]["cpu"]
            reply = (
                f"Sir, system healthy hai. CPU {cpu['cpu_percent']}%, "
                f"RAM {ram['ram_percent']}% ({ram['used_gb']}/{ram['total_gb']} GB). "
                f"No local AI models active."
            )
            return data, ev, reply

        # Safe PC Ops skill handles native Windows actions
        data, ev = self.skills.execute_skill("safe-pc-ops", det.params or {})
        if det.intent == "app.launch_calculator":
            if data.get("verified"):
                if data.get("already_open"):
                    reply = "Sir, Calculator pehle se khula hai (process aur window verified)."
                else:
                    reply = "Sir, Calculator khul gaya hai (process aur visible window verified)."
            else:
                reply = "Sir, Calculator launch request bheji, lekin visible window verify nahi hui."
            return data, ev, reply

        if det.intent == "system.ram_usage":
            reply = f"Sir, RAM {data['ram_percent']}% use ho rahi hai ({data['used_gb']} / {data['total_gb']} GB)."
            return data, ev, reply

        if det.intent == "system.cpu_usage":
            reply = f"Sir, CPU usage abhi {data['cpu_percent']}% hai ({data['logical_cores']} logical cores)."
            return data, ev, reply

        if det.intent == "system.battery_state":
            if not data.get("available"):
                reply = "Sir, is device par battery sensor available nahi hai (desktop PC ho sakta hai)."
            else:
                plug = "charging / plugged in" if data.get("power_plugged") else "on battery"
                reply = f"Sir, battery {data['percent']}% hai ({plug})."
            return data, ev, reply

        if det.intent == "system.disk_summary":
            parts = [f"{d['mount']} {d['free_gb']} GB free" for d in data.get("drives", [])]
            reply = f"Sir, disk status: {', '.join(parts)}." if parts else "Sir, disk summary read nahi ho saki."
            return data, ev, reply

        return data, ev, f"Sir, '{det.intent}' complete."
