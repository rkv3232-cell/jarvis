"""Hermes Agent adapter boundary (NousResearch/hermes-agent, MIT).

Honest status:
- Uses verified upstream interface concepts: MCP server integration + CLI discovery.
- NEVER claims live Hermes execution unless the `hermes` CLI is actually installed
  and an explicit live call succeeds.
- Enforces circular-delegation protection via DelegationContext.
- Keeps JARVIS Core authoritative for policy, memory, and TaskTruth completion.
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from typing import Any, Optional

from adapters.base import AdapterCapability, AdapterStatus, BaseAdapter
from core.contracts import StructuredError, ToolResult
from core.delegation_guard import DelegationBlockedError, DelegationContext


@dataclass
class HermesPlanRequest:
    request_id: str
    goal: str
    allowed_mcp_tools: list[str]
    context_summary: str = ""
    timeout_sec: float = 30.0


class HermesAdapter(BaseAdapter):
    """Replaceable reasoning-side adapter for NousResearch Hermes Agent."""

    def __init__(self, *, cli_path: Optional[str] = None) -> None:
        self._cli_override = cli_path

    def detect_installation(self) -> dict[str, Any]:
        binary = self._cli_override or shutil.which("hermes")
        if not binary:
            return {
                "installed": False,
                "binary": None,
                "version": None,
                "mode": "mcp_client_contract_only",
            }
        version = None
        try:
            proc = subprocess.run(
                [binary, "--version"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if proc.returncode == 0:
                version = (proc.stdout or proc.stderr).strip()[:120]
        except Exception:
            version = None
        return {
            "installed": True,
            "binary": binary,
            "version": version,
            "mode": "cli_detected_unverified",
        }

    def capability_info(self) -> AdapterCapability:
        info = self.detect_installation()
        return AdapterCapability(
            adapter_id="hermes",
            display_name="Hermes Agent (NousResearch)",
            role="Optional reasoning planner connected over JARVIS MCP stdio",
            status=AdapterStatus.PLANNED if info["installed"] else AdapterStatus.BLOCKED,
            capabilities=["mcp_config_template", "plan_contract", "delegation_guard"],
            notes=(
                f"Detected CLI at {info['binary']} (live test pending)."
                if info["installed"]
                else "Hermes CLI not installed on this device; adapter contract ready."
            ),
        )

    def build_mcp_client_entry(self, *, python_exe: str, repo_root: str) -> dict[str, Any]:
        """Return safe narrow MCP stdio server entry for Hermes config mapping."""
        return {
            "server_name": "jarvis-core",
            "transport": "stdio",
            "command": python_exe,
            "args": ["-m", "mcp_server.server", "--repo-root", repo_root],
            "note": "JARVIS-side adapter mapping; map keys into verified upstream Hermes MCP schema.",
        }

    def execute(self, action: str, params: dict[str, Any], *, timeout_sec: float = 15.0) -> ToolResult:
        _ = timeout_sec
        req_id = str(params.get("request_id", "hermes-req"))
        delegation: Optional[DelegationContext] = params.get("delegation")
        ctx = delegation or DelegationContext(request_id=req_id)
        try:
            next_ctx = ctx.descend("hermes")
        except DelegationBlockedError as exc:
            return ToolResult(
                tool_name=f"hermes.{action}",
                ok=False,
                error=StructuredError(code=exc.code, message=exc.message),
            )

        info = self.detect_installation()
        if action == "status":
            return ToolResult(
                tool_name="hermes.status",
                ok=True,
                output={**info, "delegation_chain": next_ctx.chain, "authoritative_task_truth": "jarvis-core"},
            )

        if not info["installed"]:
            return ToolResult(
                tool_name=f"hermes.{action}",
                ok=False,
                error=StructuredError(
                    code="HERMES_NOT_INSTALLED",
                    message="Hermes CLI is device par installed nahi hai (live execution unavailable).",
                ),
            )

        return ToolResult(
            tool_name=f"hermes.{action}",
            ok=False,
            error=StructuredError(
                code="HERMES_LIVE_EXECUTION_DISABLED",
                message="Hermes detected hai, lekin live execution explicit activation ke bina disabled hai.",
            ),
        )

    def cancel(self, task_id: str) -> bool:
        _ = task_id
        return False
