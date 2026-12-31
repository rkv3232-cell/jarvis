"""Narrow verified adapter boundaries for OpenSky, Open Skydive & NVIDIA tools.

Rules enforced:
- Honest CLI/repo availability detection only — ZERO fake live execution claims.
- Zero internal private IPC exposure.
- Zero silent cloud upload of screenshots.
- PolicyEngine & TaskTruth remain strictly authoritative inside JARVIS Core.
- UI-TARS-desktop remains permanently REJECTED (CVE-2026-81735 / 404).
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Optional

from adapters.base import AdapterCapability, AdapterStatus, BaseAdapter
from core.contracts import StructuredError, ToolResult

EXTERNAL_CUA_SPECS: dict[str, dict[str, Any]] = {
    "opensky": {
        "display_name": "OpenSky Desktop Agent",
        "repo": "saadkamal/opensky",
        "license": "MIT",
        "cli_names": ("opensky",),
        "role": "Optional visual GUI fallback on RAJ PC (never replaces native Windows ops)",
        "cloud_vision_default": False,
    },
    "open_skydive": {
        "display_name": "Open Skydive (provenance check needed)",
        "repo": "community forks — exact canonical upstream unverified",
        "license": "MIT/Apache-2.0 (verify fork before install)",
        "cli_names": ("skydive", "open-skydive"),
        "role": "Benchmark/reference for E2E GUI control; do not install unverified fork",
        "cloud_vision_default": False,
    },
    "noca": {
        "display_name": "NVIDIA NOCA",
        "repo": "NVIDIA/NOCA",
        "license": "Apache-2.0",
        "cli_names": ("noca",),
        "role": "Optional cloud-assisted computer-use profile (RAJ PC prep only)",
        "cloud_vision_default": False,
    },
    "nemoclaw": {
        "display_name": "NVIDIA NemoClaw",
        "repo": "NVIDIA/NemoClaw",
        "license": "Apache-2.0",
        "cli_names": ("nemoclaw",),
        "role": "Optional policy-wrapped agent sandbox runtime (Linux/WSL/RAJ PC evaluation)",
        "cloud_vision_default": False,
    },
    "openshell": {
        "display_name": "NVIDIA OpenShell",
        "repo": "NVIDIA/OpenShell",
        "license": "Apache-2.0",
        "cli_names": ("openshell",),
        "role": "Optional isolated sandbox execution boundary (heavy runtime; off Laptop)",
        "cloud_vision_default": False,
    },
}


class ExternalCUAAdapter(BaseAdapter):
    """Unified narrow availability & safety boundary for external CUA / sandbox stacks."""

    def __init__(self, adapter_id: str, *, local_checkout: Optional[Path] = None) -> None:
        key = adapter_id.strip().lower()
        if key not in EXTERNAL_CUA_SPECS:
            raise ValueError(f"Unsupported external CUA adapter: {adapter_id}")
        self.adapter_id = key
        self.spec = EXTERNAL_CUA_SPECS[key]
        self.local_checkout = Path(local_checkout) if local_checkout else None

    def detect_status(self) -> dict[str, Any]:
        cli_found = None
        for name in self.spec["cli_names"]:
            found = shutil.which(name)
            if found:
                cli_found = found
                break
        checkout_exists = bool(self.local_checkout and self.local_checkout.exists())
        return {
            "adapter_id": self.adapter_id,
            "repo": self.spec["repo"],
            "license": self.spec["license"],
            "cli_installed": cli_found is not None,
            "cli_path": cli_found,
            "checkout_exists": checkout_exists,
            "cloud_vision_upload_allowed": False,
            "requires_explicit_approval": True,
            "task_truth_owner": "jarvis-core",
        }

    def capability_info(self) -> AdapterCapability:
        st = self.detect_status()
        installed = st["cli_installed"] or st["checkout_exists"]
        return AdapterCapability(
            adapter_id=self.adapter_id,
            display_name=self.spec["display_name"],
            role=self.spec["role"],
            status=AdapterStatus.PLANNED if installed else AdapterStatus.BLOCKED,
            capabilities=["availability_probe", "handoff_contract"],
            notes=(
                "Detected locally (live execution requires explicit RAJ PC validation)."
                if installed
                else "Not installed on Laptop; boundary ready for RAJ PC evaluation."
            ),
        )

    def execute(self, action: str, params: dict[str, Any], *, timeout_sec: float = 15.0) -> ToolResult:
        _ = timeout_sec
        if action == "status":
            return ToolResult(tool_name=f"{self.adapter_id}.status", ok=True, output=self.detect_status())
        if params.get("upload_screenshot"):
            return ToolResult(
                tool_name=f"{self.adapter_id}.{action}",
                ok=False,
                error=StructuredError(
                    code="SILENT_CLOUD_SCREENSHOT_BLOCKED",
                    message="Explicit user approval ke bina screenshot cloud destination par nahi bheja jayega.",
                ),
            )
        return ToolResult(
            tool_name=f"{self.adapter_id}.{action}",
            ok=False,
            error=StructuredError(
                code=f"{self.adapter_id.upper()}_NOT_ACTIVATED",
                message=f"{self.spec['display_name']} is device par active/installed nahi hai.",
            ),
        )

    def cancel(self, task_id: str) -> bool:
        _ = task_id
        return False


def list_external_cua_statuses() -> list[dict[str, Any]]:
    return [ExternalCUAAdapter(k).detect_status() for k in EXTERNAL_CUA_SPECS]
