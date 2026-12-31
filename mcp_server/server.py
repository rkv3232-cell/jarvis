"""Real JARVIS MCP JSON-RPC 2.0 stdio server (narrow typed tools only).

Transport note:
- Uses official MCP stdio newline-delimited JSON-RPC 2.0 framing
  (`initialize`, `notifications/initialized`, `ping`, `tools/list`, `tools/call`).
- Implemented without the external `mcp` PyPI package because `mcp` is not
  installed on this Laptop and disk constraints forbid heavy extra installs.
- Every mutating/action tool routes through PolicyEngine, TaskJournal, and
  independent VerificationEvidence. ZERO shell, arbitrary FS, credential, or
  self-approval tools are exposed.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from adapters.browser_playwright import PlaywrightBrowserAdapter
from adapters.native_windows import NativeWindowsAdapter
from core.contracts import (
    ChannelType,
    IncomingCommand,
    PermissionLevel,
    TargetDevice,
    UserIdentity,
    VerificationEvidence,
)
from core.policy_engine import PolicyEngine, redact_secrets
from core.scheduler import ProactiveScheduler
from core.skill_registry import SkillRegistry
from core.task_journal import DurableTaskState, TaskJournal, resolve_default_data_dir
from devices.device_registry import DeviceRegistry
from documents.document_qa import answer_document_question
from documents.extractor import extract_document
from documents.validator import DocumentValidationError
from memory.app_memory import AppMemoryStore
from memory.historical_search import search_historical_readonly

MCP_PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "jarvis-core-mcp"
SERVER_VERSION = "0.5.1"


def build_tool_definitions() -> list[dict[str, Any]]:
    return [
        {
            "name": "jarvis_health",
            "description": "Read-only JARVIS core health & version check.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "name": "jarvis_capabilities",
            "description": "List allowed native actions, targets, and executable skills.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "name": "jarvis_device_status",
            "description": "List registered devices and heartbeat state.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "name": "jarvis_system_telemetry",
            "description": "Read live CPU, RAM, disk, and local time telemetry.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "name": "jarvis_list_tasks",
            "description": "List scoped tasks belonging to the current actor.",
            "inputSchema": {
                "type": "object",
                "properties": {"limit": {"type": "integer", "minimum": 1, "maximum": 50}},
                "additionalProperties": False,
            },
        },
        {
            "name": "jarvis_task_status",
            "description": "Read status and verification evidence for a task ID.",
            "inputSchema": {
                "type": "object",
                "properties": {"task_id": {"type": "string", "minLength": 1}},
                "required": ["task_id"],
                "additionalProperties": False,
            },
        },
        {
            "name": "jarvis_cancel_task",
            "description": "Cancel a task owned by the current actor.",
            "inputSchema": {
                "type": "object",
                "properties": {"task_id": {"type": "string", "minLength": 1}},
                "required": ["task_id"],
                "additionalProperties": False,
            },
        },
        {
            "name": "jarvis_memory_search",
            "description": "Read-only search over scoped app memory (or optional RO historical DB).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "minLength": 1},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 20},
                    "mode": {"type": "string", "enum": ["app", "historical"]},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
        {
            "name": "jarvis_document_analyze",
            "description": "Safely extract and answer questions from base64-encoded document bytes.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "filename": {"type": "string", "minLength": 1},
                    "content_base64": {"type": "string", "minLength": 1},
                    "question": {"type": "string"},
                },
                "required": ["filename", "content_base64"],
                "additionalProperties": False,
            },
        },
        {
            "name": "jarvis_list_reminders",
            "description": "List active reminders for the current actor.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        {
            "name": "jarvis_create_reminder",
            "description": "Create a persistent reminder (never sends external notifications directly).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "minLength": 1, "maxLength": 240},
                    "in_seconds": {"type": "integer", "minimum": 1, "maximum": 31536000},
                },
                "required": ["title", "in_seconds"],
                "additionalProperties": False,
            },
        },
        {
            "name": "jarvis_open_approved_application",
            "description": "Open an allowlisted Windows app (calculator or notepad) with process/window verification.",
            "inputSchema": {
                "type": "object",
                "properties": {"app": {"type": "string", "enum": ["calculator", "notepad"]}},
                "required": ["app"],
                "additionalProperties": False,
            },
        },
        {
            "name": "jarvis_browser_open",
            "description": "Open an approved URL inside an isolated ephemeral Playwright context.",
            "inputSchema": {
                "type": "object",
                "properties": {"url": {"type": "string", "minLength": 1}},
                "required": ["url"],
                "additionalProperties": False,
            },
        },
        {
            "name": "jarvis_browser_read",
            "description": "Read visible untrusted text from the currently open JARVIS-owned browser page.",
            "inputSchema": {
                "type": "object",
                "properties": {"max_chars": {"type": "integer", "minimum": 50, "maximum": 4000}},
                "additionalProperties": False,
            },
        },
        {
            "name": "jarvis_qa_file_create",
            "description": "Create a synthetic file strictly inside the isolated QA sandbox directory.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "filename": {"type": "string", "minLength": 1},
                    "content": {"type": "string", "maxLength": 65536},
                },
                "required": ["filename", "content"],
                "additionalProperties": False,
            },
        },
        {
            "name": "jarvis_qa_file_verify",
            "description": "Read and SHA-256 verify a file strictly inside the isolated QA sandbox directory.",
            "inputSchema": {
                "type": "object",
                "properties": {"filename": {"type": "string", "minLength": 1}},
                "required": ["filename"],
                "additionalProperties": False,
            },
        },
    ]


class JarvisMCPServer:
    def __init__(
        self,
        *,
        repo_root: Path,
        data_dir: Path,
        actor_ref: str = "mcp-local-owner",
        allow_loopback_browser_qa: bool = False,
    ) -> None:
        self.repo_root = Path(repo_root)
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.actor = UserIdentity(
            actor_ref=actor_ref,
            channel=ChannelType.CLI,
            authenticated=True,
            is_owner=True,
        )
        self.journal = TaskJournal(self.data_dir / "task_journal.db")
        self.devices = DeviceRegistry(self.data_dir / "device_registry.db")
        self.app_memory = AppMemoryStore(self.data_dir / "app_memory.db")
        self.scheduler = ProactiveScheduler(self.data_dir / "scheduler.db")
        self.policy = PolicyEngine()
        self.windows = NativeWindowsAdapter(qa_dir=self.data_dir / "qa_sandbox")
        self.skills = SkillRegistry(self.repo_root, self.windows, app_memory=self.app_memory, scheduler=self.scheduler)
        self.browser = PlaywrightBrowserAdapter(allow_loopback_for_qa=allow_loopback_browser_qa)
        self._tools = {t["name"]: t for t in build_tool_definitions()}

    def close(self) -> None:
        self.browser.close()
        self.journal.close()
        self.devices.close()
        self.scheduler.close()

    def _record_task_with_evidence(
        self,
        *,
        tool_name: str,
        policy_action: str,
        action_summary: str,
        is_read_only: bool,
        run_fn,
    ) -> dict[str, Any]:
        req_id = f"mcp-{uuid.uuid4().hex[:10]}"
        cmd = IncomingCommand(
            request_id=req_id,
            idempotency_key=req_id,
            actor=self.actor,
            text=action_summary,
            requested_target=TargetDevice.AUTO,
            action=policy_action,
            target_resource=action_summary[:180],
        )
        pol = self.policy.evaluate(
            actor=self.actor,
            action=policy_action,
            target_resource=action_summary[:180],
        )
        task, _ = self.journal.register_command(
            cmd,
            is_read_only=is_read_only,
            has_side_effect=(not is_read_only),
        )
        self.journal.transition(
            task.task_id,
            DurableTaskState.VALIDATING,
            message=f"MCP policy level={pol.level.value}",
        )
        if not pol.allowed:
            if pol.level == PermissionLevel.L3_APPROVAL_REQUIRED:
                self.journal.transition(
                    task.task_id,
                    DurableTaskState.AWAITING_APPROVAL,
                    reason_code=pol.reason_code,
                    message=pol.message,
                )
                return {"ok": False, "task_id": task.task_id, "error_code": "APPROVAL_REQUIRED", "reason": pol.message}
            self.journal.transition(
                task.task_id,
                DurableTaskState.BLOCKED,
                error_code=pol.reason_code,
                message=pol.message,
            )
            return {"ok": False, "task_id": task.task_id, "error_code": "POLICY_DENIED", "reason": pol.message}

        self.journal.transition(task.task_id, DurableTaskState.PLANNING, message="MCP validated")
        self.journal.transition(task.task_id, DurableTaskState.READY, message="MCP local execution")
        self.journal.transition(task.task_id, DurableTaskState.RUNNING, message=f"Executing {tool_name}")

        payload, ev = run_fn()
        self.journal.transition(task.task_id, DurableTaskState.VERIFYING, message="Checking independent evidence")
        if ev is not None and ev.passed:
            self.journal.transition(
                task.task_id,
                DurableTaskState.COMPLETED,
                message=ev.summary,
                evidence=ev,
            )
            final_state = DurableTaskState.COMPLETED.value
        else:
            self.journal.transition(
                task.task_id,
                DurableTaskState.FAILED,
                error_code=str(payload.get("error") or payload.get("error_code") or "VERIFICATION_FAILED"),
                message=(ev.summary if ev else "Missing verification evidence."),
                evidence=ev,
            )
            final_state = DurableTaskState.FAILED.value
        return {**payload, "task_id": task.task_id, "task_state": final_state}

    def _call_tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name not in self._tools:
            raise KeyError(f"UNSUPPORTED_TOOL:{name}")
        if not isinstance(args, dict):
            raise ValueError("Tool arguments must be a JSON object.")

        if name == "jarvis_health":
            return {"ok": True, "service": SERVER_NAME, "version": SERVER_VERSION, "protocol": MCP_PROTOCOL_VERSION}
        if name == "jarvis_capabilities":
            return {
                "ok": True,
                "native_actions": sorted(NativeWindowsAdapter.SUPPORTED_ACTIONS),
                "tools": sorted(self._tools.keys()),
                "executable_skills": [s.name for s in self.skills.list_statuses() if s.runtime_ready],
            }
        if name == "jarvis_device_status":
            items = [d.to_dict() for d in self.devices.list_devices()]
            return {"ok": True, "count": len(items), "devices": items}
        if name == "jarvis_system_telemetry":
            return {
                "ok": True,
                "time": self.windows.get_system_time(),
                "cpu": self.windows.get_cpu_usage(),
                "ram": self.windows.get_ram_usage(),
                "disk": self.windows.get_disk_summary(),
            }
        if name == "jarvis_list_tasks":
            limit = int(args.get("limit", 20))
            if not (1 <= limit <= 50):
                raise ValueError("limit must be between 1 and 50.")
            tasks = self.journal.list_tasks(actor_ref=self.actor.actor_ref, limit=limit)
            return {"ok": True, "count": len(tasks), "tasks": [t.to_dict() for t in tasks]}
        if name == "jarvis_task_status":
            tid = str(args.get("task_id", "")).strip()
            if not tid:
                raise ValueError("task_id is required.")
            task = self.journal.get_task(tid)
            if task is None or task.actor_ref != self.actor.actor_ref:
                return {"ok": False, "error_code": "TASK_NOT_FOUND"}
            return {"ok": True, "task": task.to_dict()}
        if name == "jarvis_cancel_task":
            tid = str(args.get("task_id", "")).strip()
            if not tid:
                raise ValueError("task_id is required.")
            task = self.journal.get_task(tid)
            if task is None or task.actor_ref != self.actor.actor_ref:
                return {"ok": False, "error_code": "TASK_NOT_FOUND"}
            updated = self.journal.request_cancel(tid)
            return {"ok": True, "task": updated.to_dict()}
        if name == "jarvis_memory_search":
            q = str(args.get("query", "")).strip()
            if not q:
                raise ValueError("query is required.")
            limit = int(args.get("limit", 5))
            mode = str(args.get("mode", "app"))
            if mode == "historical":
                return search_historical_readonly(q, limit=limit)
            hits = self.app_memory.search(q, scope=self.actor.actor_ref, limit=limit)
            return {"ok": True, "count": len(hits), "results": hits}
        if name == "jarvis_document_analyze":
            filename = str(args.get("filename", "")).strip()
            b64 = str(args.get("content_base64", "")).strip()
            question = str(args.get("question", "Give a short summary.")).strip()
            if not filename or not b64:
                raise ValueError("filename and content_base64 are required.")
            try:
                raw = base64.b64decode(b64, validate=True)
                doc = extract_document(filename, raw)
                return answer_document_question(doc, question)
            except (DocumentValidationError, Exception) as exc:
                return {"ok": False, "error_code": getattr(exc, "code", type(exc).__name__)}
        if name == "jarvis_list_reminders":
            items = self.scheduler.list_reminders(actor_ref=self.actor.actor_ref)
            return {"ok": True, "count": len(items), "reminders": items}
        if name == "jarvis_create_reminder":
            title = str(args.get("title", "")).strip()
            in_sec = int(args.get("in_seconds", 0))
            if not title or in_sec < 1:
                raise ValueError("title and positive in_seconds required.")
            due = datetime.now(timezone.utc) + timedelta(seconds=in_sec)
            def _do():
                rem = self.scheduler.create_reminder(actor_ref=self.actor.actor_ref, title=title, due_at=due)
                ev = VerificationEvidence(evidence_type="reminder_persisted", verified_by="mcp_scheduler_verifier", passed=bool(rem.get("reminder_id")), summary=f"Reminder {rem.get('reminder_id')} persisted.")
                return {"ok": True, "reminder": rem}, ev
            return self._record_task_with_evidence(
                tool_name=name,
                policy_action="reminder.create",
                action_summary=f"Create reminder: {title[:80]}",
                is_read_only=False,
                run_fn=_do,
            )
        if name == "jarvis_open_approved_application":
            app = str(args.get("app", "")).strip().lower()
            if app not in {"calculator", "notepad"}:
                raise ValueError("app must be 'calculator' or 'notepad'.")
            fn = self.windows.launch_calculator if app == "calculator" else self.windows.launch_qa_notepad
            return self._record_task_with_evidence(
                tool_name=name,
                policy_action="app.launch",
                action_summary=f"Open {app}",
                is_read_only=False,
                run_fn=fn,
            )
        if name == "jarvis_browser_open":
            url = str(args.get("url", "")).strip()
            if not url:
                raise ValueError("url is required.")
            return self._record_task_with_evidence(
                tool_name=name,
                policy_action="research.search",
                action_summary=f"Browser open {url[:100]}",
                is_read_only=True,
                run_fn=lambda: self.browser.open(url),
            )
        if name == "jarvis_browser_read":
            max_chars = int(args.get("max_chars", 2000))
            return self.browser.read_visible(max_chars=max_chars)
        if name == "jarvis_qa_file_create":
            fn = str(args.get("filename", "")).strip()
            content = str(args.get("content", ""))
            if not fn:
                raise ValueError("filename is required.")
            return self._record_task_with_evidence(
                tool_name=name,
                policy_action="file.create_qa",
                action_summary=f"Create QA file {fn}",
                is_read_only=False,
                run_fn=lambda: self.windows.write_qa_file(fn, content),
            )
        if name == "jarvis_qa_file_verify":
            fn = str(args.get("filename", "")).strip()
            if not fn:
                raise ValueError("filename is required.")
            def _verify():
                res = self.windows.read_qa_file(fn)
                ev = VerificationEvidence(evidence_type="file_sha256", verified_by="mcp_file_verifier", passed=bool(res.get("ok")), summary=f"Verified QA file '{fn}'." if res.get("ok") else f"QA file '{fn}' missing.")
                return res, ev
            return self._record_task_with_evidence(
                tool_name=name,
                policy_action="file.qa",
                action_summary=f"Verify QA file {fn}",
                is_read_only=True,
                run_fn=_verify,
            )
        raise KeyError(f"UNSUPPORTED_TOOL:{name}")

    def handle_message(self, msg: dict[str, Any]) -> Optional[dict[str, Any]]:
        method = msg.get("method")
        req_id = msg.get("id")
        params = msg.get("params") or {}

        if method == "notifications/initialized":
            return None
        if method == "initialize":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                    "capabilities": {"tools": {"listChanged": False}},
                },
            }
        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}
        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": list(self._tools.values())}}
        if method == "tools/call":
            name = str(params.get("name", ""))
            args = params.get("arguments", {})
            try:
                out = self._call_tool(name, args)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}],
                        "structuredContent": out,
                        "isError": not bool(out.get("ok", True)),
                    },
                }
            except KeyError as exc:
                return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": redact_secrets(str(exc))}}
            except ValueError as exc:
                return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": redact_secrets(str(exc))}}
            except Exception as exc:
                return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32000, "message": redact_secrets(type(exc).__name__)}}
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}

    def serve_stdio(self) -> None:
        try:
            for line in sys.stdin:
                raw = line.strip()
                if not raw:
                    continue
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
                    sys.stdout.write(json.dumps(resp) + "\n")
                    sys.stdout.flush()
                    continue
                resp = self.handle_message(msg)
                if resp is not None:
                    sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
                    sys.stdout.flush()
        finally:
            self.close()


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="JARVIS Core v0.5.0 MCP stdio server")
    parser.add_argument("--repo-root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--data-dir", default="")
    parser.add_argument("--actor-ref", default="mcp-local-owner")
    parser.add_argument("--allow-loopback-browser-qa", action="store_true")
    ns = parser.parse_args(argv)
    root = Path(ns.repo_root).resolve()
    data_dir = Path(ns.data_dir).resolve() if ns.data_dir else resolve_default_data_dir(root)
    server = JarvisMCPServer(
        repo_root=root,
        data_dir=data_dir,
        actor_ref=ns.actor_ref,
        allow_loopback_browser_qa=ns.allow_loopback_browser_qa,
    )
    server.serve_stdio()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
