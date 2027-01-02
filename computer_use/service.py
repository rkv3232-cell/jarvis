"""Central ComputerUseService wired into FastAPI Brain & Desktop UI (v1.0.0-rc3)."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any, Optional

from adapters.browser_playwright import PlaywrightBrowserAdapter
from adapters.external_cua import ExternalCUAAdapter
from adapters.hermes_adapter import HermesAdapter
from adapters.openclaw_adapter import OpenClawAdapter
from computer_use.cancellation import ActionCancellationController
from computer_use.scoped_files import ScopedFileOps
from computer_use.screen_capture import ScreenCaptureService
from computer_use.window_inspector import WindowInspector
from computer_use.workflows import (
    run_workflow_browser,
    run_workflow_calculator,
    run_workflow_editor_save,
    run_workflow_offline_pc,
    run_workflow_screen_vision,
)


class ComputerUseService:
    """Single authoritative controller uniting Tiers 1-4 behind PolicyEngine & Cancellation."""

    def __init__(
        self,
        *,
        repo_root: Path,
        qa_dir: Path,
        device_id: str = "raj-laptop-node",
        cancellation: Optional[ActionCancellationController] = None,
    ) -> None:
        self.repo_root = Path(repo_root)
        self.qa_dir = Path(qa_dir)
        self.device_id = device_id
        self.cancellation = cancellation or ActionCancellationController()
        self.windows = WindowInspector()
        self.capture = ScreenCaptureService(inspector=self.windows)
        self.files = ScopedFileOps(self.qa_dir / "cu_files")
        # Lazy Playwright instance — never launches Chromium until explicitly called!
        self._browser_cap = PlaywrightBrowserAdapter(allow_loopback_for_qa=True).capability_info()

    def opensky_and_external_status(self) -> dict[str, Any]:
        opensky_dir = self.repo_root.parent / "opensky"
        skydive_dir = self.repo_root.parent / "open-skydive"
        return {
            "opensky_checkout_present": opensky_dir.exists(),
            "skydive_checkout_present": skydive_dir.exists(),
            "opensky_template": (self.repo_root / "config" / "opensky.yaml.template").exists(),
            "opensky_runtime_status": "TEMPLATE_ONLY_MISSING_CHECKOUT" if not opensky_dir.exists() else "CHECKOUT_PRESENT_UNVERIFIED",
            "external_cua_boundary": {k: (v.value if hasattr(v, "value") else v) for k, v in asdict(ExternalCUAAdapter("opensky", local_checkout=opensky_dir if opensky_dir.exists() else None).capability_info()).items()},
            "noca": ExternalCUAAdapter("noca").detect_status(),
            "nemoclaw": ExternalCUAAdapter("nemoclaw").detect_status(),
            "openshell": ExternalCUAAdapter("openshell").detect_status(),
            "hermes": HermesAdapter().detect_installation(),
            "openclaw": OpenClawAdapter(native_telegram_active=False).detect_installation(),
        }

    def status(self) -> dict[str, Any]:
        return {
            "device_id": self.device_id,
            "continuous_screen_capture": False,
            "cloud_vision_status": "BLOCKED",
            "private_camera": "OFF",
            "playwright": {k: (v.value if hasattr(v, "value") else v) for k, v in asdict(self._browser_cap).items()},
            "cancellation": self.cancellation.snapshot(),
            "external": self.opensky_and_external_status(),
            "qa_workspace_root": str(self.files.root_dir.resolve()),
        }

    def cancel_all(self, reason: str = "EMERGENCY_STOP") -> dict[str, Any]:
        res = self.cancellation.cancel_all(reason=reason)
        discarded = self.capture.discard_all()
        res["discarded_frames"] = discarded
        return res

    def run_workflow(self, name: str, *, orchestrator: Any = None, actor: Any = None) -> dict[str, Any]:
        key = (name or "").strip().lower()
        if key in {"workflow_a", "editor", "notepad"}:
            return run_workflow_editor_save(files=self.files, cancel=self.cancellation, device_id=self.device_id).to_dict()
        if key in {"workflow_b", "calculator", "calc"}:
            return run_workflow_calculator(cancel=self.cancellation, device_id=self.device_id).to_dict()
        if key in {"workflow_c", "browser"}:
            return run_workflow_browser(repo_root=self.repo_root, cancel=self.cancellation, device_id=self.device_id).to_dict()
        if key in {"workflow_d", "screen", "vision"}:
            return run_workflow_screen_vision(capture_svc=self.capture, qa_dir=self.qa_dir, cancel=self.cancellation, device_id=self.device_id).to_dict()
        if key in {"workflow_e", "offline_pc"}:
            if orchestrator is None or actor is None:
                return {"ok": False, "error_code": "MISSING_ORCHESTRATOR"}
            return run_workflow_offline_pc(orchestrator=orchestrator, actor=actor, device_id=self.device_id).to_dict()
        return {"ok": False, "error_code": "UNKNOWN_WORKFLOW", "message": f"Unknown workflow: {name}"}
