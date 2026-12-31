"""Independent adapter boundaries for JARVIS external integrations.

All adapters are replaceable and MUST pass through JARVIS Core's PolicyEngine
and TaskController. No adapter may self-approve actions or certify COMPLETED.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional

from core.contracts import StructuredError, ToolResult


class AdapterStatus(str, Enum):
    PLANNED = "planned"
    NOT_CONFIGURED = "not_configured"
    NOT_CONNECTED = "not_connected"
    READY = "ready"
    DEGRADED = "degraded"
    BLOCKED = "blocked"


@dataclass
class AdapterCapability:
    adapter_id: str
    display_name: str
    role: str
    status: AdapterStatus
    capabilities: list[str] = field(default_factory=list)
    notes: str = ""


class BaseAdapter(ABC):
    """Minimal contract implemented by every future integration adapter."""

    @abstractmethod
    def capability_info(self) -> AdapterCapability:
        """Return honest live status and declared capabilities."""

    @abstractmethod
    def execute(self, action: str, params: dict[str, Any], *, timeout_sec: float = 15.0) -> ToolResult:
        """Execute a typed action through this adapter."""

    @abstractmethod
    def cancel(self, task_id: str) -> bool:
        """Request immediate cancellation for an in-flight adapter task."""


class PlannedAdapter(BaseAdapter):
    """Honest placeholder adapter that refuses fake execution."""

    def __init__(self, info: AdapterCapability) -> None:
        self._info = info

    def capability_info(self) -> AdapterCapability:
        return self._info

    def execute(self, action: str, params: dict[str, Any], *, timeout_sec: float = 15.0) -> ToolResult:
        _ = (params, timeout_sec)
        return ToolResult(
            tool_name=f"{self._info.adapter_id}.{action}",
            ok=False,
            error=StructuredError(
                code="ADAPTER_NOT_CONNECTED",
                message=f"Adapter '{self._info.display_name}' abhi foundation phase mein connected nahi hai.",
                retryable=False,
                details={"status": self._info.status.value},
            ),
        )

    def cancel(self, task_id: str) -> bool:
        _ = task_id
        return False


def get_planned_adapter_registry() -> list[AdapterCapability]:
    """Return honest foundation inventory of the 10 planned adapter boundaries."""
    return [
        AdapterCapability(
            adapter_id="hermes_agent",
            display_name="Hermes Agent",
            role="Replaceable reasoning, memory & skill-loop adapter",
            status=AdapterStatus.PLANNED,
            capabilities=["reasoning.plan", "skills.propose", "mcp.client"],
            notes="Template created; evaluation required before enabling.",
        ),
        AdapterCapability(
            adapter_id="openclaw",
            display_name="OpenClaw Gateway",
            role="Optional omnichannel messaging & voice gateway (single receiver rule)",
            status=AdapterStatus.PLANNED,
            capabilities=["channel.telegram", "mcp.serve"],
            notes="Only one Telegram receiver may be active at a time.",
        ),
        AdapterCapability(
            adapter_id="nvidia_noca",
            display_name="NVIDIA NOCA",
            role="Sandboxed computer-use target controller (BYOM Cloud Vision)",
            status=AdapterStatus.PLANNED,
            capabilities=["gui.computer", "browser.cdp", "terminal.shell"],
            notes="Requires WSL2/Docker OpenShell evaluation on RAJ PC.",
        ),
        AdapterCapability(
            adapter_id="nvidia_nemoclaw",
            display_name="NVIDIA NemoClaw / OpenShell",
            role="Security sandbox wrapper for credential/network isolation",
            status=AdapterStatus.PLANNED,
            capabilities=["sandbox.isolate"],
            notes="Evaluation deferred to RAJ PC.",
        ),
        AdapterCapability(
            adapter_id="opensky",
            display_name="OpenSky",
            role="Optional desktop visual control adapter",
            status=AdapterStatus.NOT_CONNECTED,
            capabilities=["gui.observe", "gui.action"],
            notes="Legacy checkout missing on laptop; verify on RAJ PC.",
        ),
        AdapterCapability(
            adapter_id="open_skydive",
            display_name="Open Skydive",
            role="Alternative computer-use benchmark candidate",
            status=AdapterStatus.NOT_CONNECTED,
            capabilities=["gui.observe", "gui.action"],
            notes="Legacy checkout missing on laptop; verify upstream fork/license.",
        ),
        AdapterCapability(
            adapter_id="playwright",
            display_name="Microsoft Playwright",
            role="Deterministic browser automation with dedicated QA profile",
            status=AdapterStatus.PLANNED,
            capabilities=["browser.navigate", "browser.assert"],
            notes="To be wired for research & QA verification.",
        ),
        AdapterCapability(
            adapter_id="native_windows",
            display_name="Native Windows Control",
            role="Fast deterministic Windows APIs (pywinauto / Win32) with window proof",
            status=AdapterStatus.PLANNED,
            capabilities=["app.launch", "window.verify", "system.info"],
            notes="Must enforce B01 COM lifetime safety and B02 window proof.",
        ),
        AdapterCapability(
            adapter_id="cloud_providers",
            display_name="Cloud Model Providers",
            role="Cloud-first Groq / OpenRouter / Gemini routing (no local models in v1.0)",
            status=AdapterStatus.NOT_CONFIGURED,
            capabilities=["llm.fast", "llm.reasoning", "vision.approved", "stt.cloud", "tts.cloud"],
            notes="Loader implemented in core/model_router.py; API keys pending local .env.",
        ),
        AdapterCapability(
            adapter_id="mcp",
            display_name="MCP Python SDK",
            role="Narrow typed tool contract bridge between Core and external tools",
            status=AdapterStatus.PLANNED,
            capabilities=["mcp.tools", "mcp.stdio"],
            notes="All MCP tool calls pass through PolicyEngine first.",
        ),
    ]
