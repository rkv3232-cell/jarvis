"""OpenClaw gateway connector boundary (openclaw/openclaw, MIT).

Strict architecture rules:
- Single Telegram receiver ownership: NEVER activate OpenClaw Telegram polling
  while JARVIS native Telegram receiver is active.
- Single authoritative task journal & policy engine (JARVIS Core).
- Zero duplicate persistent personal memory.
- Enforces circular-delegation & call-depth guard (DelegationContext).
"""

from __future__ import annotations

import shutil
import subprocess
from typing import Any, Optional

from adapters.base import AdapterCapability, AdapterStatus, BaseAdapter
from core.contracts import StructuredError, ToolResult
from core.delegation_guard import DelegationBlockedError, DelegationContext


class OpenClawAdapter(BaseAdapter):
    """Replaceable omnichannel gateway boundary for OpenClaw."""

    def __init__(self, *, cli_path: Optional[str] = None, native_telegram_active: bool = False) -> None:
        self._cli_override = cli_path
        self.native_telegram_active = native_telegram_active

    def detect_installation(self) -> dict[str, Any]:
        binary = self._cli_override or shutil.which("openclaw")
        if not binary:
            return {
                "installed": False,
                "binary": None,
                "version": None,
                "telegram_receiver_allowed": False,
            }
        version = None
        try:
            proc = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=5)
            if proc.returncode == 0:
                version = (proc.stdout or proc.stderr).strip()[:120]
        except Exception:
            version = None
        return {
            "installed": True,
            "binary": binary,
            "version": version,
            "telegram_receiver_allowed": not self.native_telegram_active,
        }

    def capability_info(self) -> AdapterCapability:
        info = self.detect_installation()
        return AdapterCapability(
            adapter_id="openclaw",
            display_name="OpenClaw Gateway",
            role="Optional replaceable messaging/channel gateway (never duplicates TaskTruth or memory)",
            status=AdapterStatus.PLANNED if info["installed"] else AdapterStatus.BLOCKED,
            capabilities=["channel_boundary", "single_receiver_guard", "delegation_guard"],
            notes=(
                "OpenClaw CLI detected (production channel disabled)."
                if info["installed"]
                else "OpenClaw CLI not installed on this device; replaceable connector boundary ready."
            ),
        )

    def execute(self, action: str, params: dict[str, Any], *, timeout_sec: float = 15.0) -> ToolResult:
        _ = timeout_sec
        req_id = str(params.get("request_id", "openclaw-req"))
        delegation: Optional[DelegationContext] = params.get("delegation")
        ctx = delegation or DelegationContext(request_id=req_id)
        try:
            next_ctx = ctx.descend("openclaw")
        except DelegationBlockedError as exc:
            return ToolResult(
                tool_name=f"openclaw.{action}",
                ok=False,
                error=StructuredError(code=exc.code, message=exc.message),
            )

        if action == "claim_telegram_receiver" and self.native_telegram_active:
            return ToolResult(
                tool_name="openclaw.claim_telegram_receiver",
                ok=False,
                error=StructuredError(
                    code="DUPLICATE_TELEGRAM_RECEIVER_BLOCKED",
                    message="JARVIS native Telegram receiver active hai; ek waqt mein sirf ek receiver allowed hai.",
                ),
            )

        info = self.detect_installation()
        if action == "status":
            return ToolResult(
                tool_name="openclaw.status",
                ok=True,
                output={**info, "delegation_chain": next_ctx.chain, "memory_owner": "jarvis-core"},
            )

        if not info["installed"]:
            return ToolResult(
                tool_name=f"openclaw.{action}",
                ok=False,
                error=StructuredError(
                    code="OPENCLAW_NOT_INSTALLED",
                    message="OpenClaw CLI is device par installed nahi hai.",
                ),
            )

        return ToolResult(
            tool_name=f"openclaw.{action}",
            ok=False,
            error=StructuredError(
                code="OPENCLAW_LIVE_CHANNEL_DISABLED",
                message="OpenClaw production channel explicit activation ke bina disabled hai.",
            ),
        )

    def cancel(self, task_id: str) -> bool:
        _ = task_id
        return False


def build_gateway_comparison() -> list[dict[str, str]]:
    """Honest engineering comparison of messaging gateway options (v0.5.0)."""
    return [
        {
            "option": "A. Native JARVIS Telegram Adapter",
            "status": "Implemented & mocked-tested in v0.5.0",
            "pros": "Zero extra daemon, direct TaskJournal/Policy/Device binding, live status store, lightest RAM.",
            "cons": "Telegram-only (no WhatsApp/Discord built in).",
        },
        {
            "option": "B. Hermes Gateway",
            "status": "NOT installed on Laptop (adapter boundary ready)",
            "pros": "Pairs naturally with MCP & self-improving skill workflows.",
            "cons": "Extra runtime footprint; requires RAJ PC validation before replacing native receiver.",
        },
        {
            "option": "C. OpenClaw Gateway",
            "status": "NOT installed on Laptop (adapter boundary ready)",
            "pros": "Broad omnichannel reach (Telegram/WhatsApp/Discord/etc.).",
            "cons": "High autonomy surface; strict policy & single-receiver lock required before live trial.",
        },
    ]
