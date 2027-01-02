"""Central ComputerUseService wired into FastAPI Brain & Desktop UI (v1.0.0-rc4)."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any, Optional

from adapters.browser_playwright import PlaywrightBrowserAdapter
from adapters.external_cua import ExternalCUAAdapter
from adapters.hermes_adapter import HermesAdapter
from adapters.openclaw_adapter import OpenClawAdapter
from computer_use.cancellation import ActionCancellationController
from computer_use.real_calculator import run_real_calculator_workflow
from computer_use.real_notepad import run_real_notepad_workflow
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
from computer_use.workflows_ext import (
    run_workflow_cancel_proof,
    run_workflow_public_docs_browser,
    run_workflow_screen_vision_v2,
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
        self._browser_cap = PlaywrightBrowserAdapter(allow_loopback_for_qa=True).capability_info()
        # Session-scoped natural-language continuity (never leaks across devices/unapproved URLs)
        self.last_report: Optional[dict[str, Any]] = None
        self.nl_context: dict[str, Any] = {
            "active_app": None,
            "active_file": None,
            "active_text": "",
            "last_saved_file": None,
            "last_saved_sha256": None,
            "last_approved_page_title": None,
            "last_approved_page_url": None,
            "last_approved_hwnd": 0,
        }

    def application_matrix(self) -> list[dict[str, Any]]:
        """Explicitly separates real third-party/native apps from controlled QA fixtures."""
        return [
            {"id": "real_notepad", "name": "Microsoft Notepad", "tier": "UIA", "classification": "REAL_APP", "approval": "L2 (isolated new session)", "notes": "Hindi/English Win11 RichEditD2DPT; refuses existing user tabs."},
            {"id": "real_calculator", "name": "Windows Calculator", "tier": "UIA", "classification": "REAL_APP", "approval": "L2 (isolated new session)", "notes": "Language-independent AutomationId InvokePattern + readback."},
            {"id": "public_docs_browser", "name": "Official Python Docs (docs.python.org)", "tier": "BROWSER", "classification": "REAL_PUBLIC_READONLY", "approval": "L2 (read-only allowlist)", "notes": "Isolated Playwright Chromium; form input blocked."},
            {"id": "workflow_a", "name": "QA Editor (Disposable Win32)", "tier": "UIA", "classification": "QA_FIXTURE", "approval": "L1 (QA)", "notes": "Custom empty Edit fixture — NOT real Notepad."},
            {"id": "workflow_b", "name": "Calc Math Check (458×24)", "tier": "NATIVE", "classification": "QA_FIXTURE", "approval": "L1 (QA)", "notes": "Deterministic local math — NOT Calculator GUI."},
            {"id": "workflow_c", "name": "Local qa_site.html", "tier": "BROWSER", "classification": "QA_FIXTURE", "approval": "L1 (QA)", "notes": "Synthetic form/table/modal fixture."},
            {"id": "workflow_d_v2", "name": "Screen Vision v2 (Crop+Diff+A11y)", "tier": "SCREEN", "classification": "QA_FIXTURE", "approval": "L3 for cloud (BLOCKED)", "notes": "One-shot local RAM only; continuous capture OFF."},
            {"id": "cancel_proof", "name": "Cancellation Split-Latency Proof", "tier": "BROWSER", "classification": "QA_FIXTURE", "approval": "L1 (QA)", "notes": "Verifies signal vs stop vs cleanup & 0 actions after cancel."},
            {"id": "workflow_e", "name": "Offline PC Guard", "tier": "WORKFLOW", "classification": "QA_FIXTURE", "approval": "Target-bound", "notes": "Proves zero local fallback when RAJ PC offline."},
            {"id": "opensky", "name": "OpenSky / NOCA / NemoClaw", "tier": "EXTERNAL_BOUNDARY", "classification": "BOUNDARY_ONLY", "approval": "L3 (RAJ PC)", "notes": "Missing on Laptop; UI-TARS permanently rejected."},
        ]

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

    def status(self, *, model_rows: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
        vision_meta = self.capture.evaluate_vision_provider_metadata(model_rows or [])
        return {
            "device_id": self.device_id,
            "continuous_screen_capture": False,
            "cloud_vision_status": "BLOCKED",
            "vision_metadata": vision_meta,
            "private_camera": "OFF",
            "playwright": {k: (v.value if hasattr(v, "value") else v) for k, v in asdict(self._browser_cap).items()},
            "cancellation": self.cancellation.snapshot(),
            "application_matrix": self.application_matrix(),
            "last_report": self.last_report,
            "nl_context": dict(self.nl_context),
            "external": self.opensky_and_external_status(),
            "qa_workspace_root": str(self.files.root_dir.resolve()),
        }

    def pause(self) -> dict[str, Any]:
        return self.cancellation.pause()

    def resume(self) -> dict[str, Any]:
        return self.cancellation.resume()

    def cancel_all(self, reason: str = "EMERGENCY_STOP") -> dict[str, Any]:
        res = self.cancellation.cancel_all(reason=reason)
        discarded = self.capture.discard_all()
        res["discarded_frames"] = discarded
        return res

    def _remember_report(self, report: dict[str, Any]) -> dict[str, Any]:
        self.last_report = {
            "workflow_id": report.get("workflow_id"),
            "state": report.get("state"),
            "total_ms": report.get("total_ms"),
            "verification_ms": report.get("verification_ms"),
            "error_code": report.get("error_code"),
            "passed": bool((report.get("evidence") or {}).get("passed")),
            "summary": (report.get("evidence") or {}).get("summary", ""),
        }
        return report

    def run_workflow(
        self,
        name: str,
        *,
        orchestrator: Any = None,
        actor: Any = None,
        model_rows: Optional[list[dict[str, Any]]] = None,
        marker_text: Optional[str] = None,
    ) -> dict[str, Any]:
        key = (name or "").strip().lower()
        if key in {"real_notepad", "ms_notepad"}:
            out = run_real_notepad_workflow(files=self.files, cancel=self.cancellation, device_id=self.device_id, marker_text=marker_text).to_dict()
            if out.get("state") == "completed":
                det = (out.get("evidence") or {}).get("details") or {}
                self.nl_context["last_saved_file"] = det.get("file")
                self.nl_context["last_saved_sha256"] = det.get("sha256")
            return self._remember_report(out)
        if key in {"real_calculator", "ms_calculator", "calc_gui"}:
            out = run_real_calculator_workflow(cancel=self.cancellation, device_id=self.device_id, run_full_suite=True).to_dict()
            return self._remember_report(out)
        if key in {"public_docs_browser", "docs_browser", "python_docs"}:
            out = run_workflow_public_docs_browser(cancel=self.cancellation, device_id=self.device_id).to_dict()
            if out.get("state") == "completed":
                det = (out.get("evidence") or {}).get("details") or {}
                self.nl_context["last_approved_page_title"] = det.get("page_title")
                self.nl_context["last_approved_page_url"] = "https://docs.python.org/3/tutorial/index.html"
            return self._remember_report(out)
        if key in {"cancel_proof", "cancellation_proof"}:
            return self._remember_report(run_workflow_cancel_proof(repo_root=self.repo_root, cancel=self.cancellation, device_id=self.device_id).to_dict())
        if key in {"workflow_d_v2", "screen_v2", "vision_v2"}:
            return self._remember_report(run_workflow_screen_vision_v2(capture_svc=self.capture, qa_dir=self.qa_dir, cancel=self.cancellation, model_rows=model_rows, device_id=self.device_id).to_dict())
        if key in {"workflow_a", "editor", "notepad"}:
            return self._remember_report(run_workflow_editor_save(files=self.files, cancel=self.cancellation, device_id=self.device_id).to_dict())
        if key in {"workflow_b", "calculator", "calc"}:
            return self._remember_report(run_workflow_calculator(cancel=self.cancellation, device_id=self.device_id).to_dict())
        if key in {"workflow_c", "browser"}:
            return self._remember_report(run_workflow_browser(repo_root=self.repo_root, cancel=self.cancellation, device_id=self.device_id).to_dict())
        if key in {"workflow_d", "screen", "vision"}:
            return self._remember_report(run_workflow_screen_vision(capture_svc=self.capture, qa_dir=self.qa_dir, cancel=self.cancellation, device_id=self.device_id).to_dict())
        if key in {"workflow_e", "offline_pc"}:
            if orchestrator is None or actor is None:
                return {"ok": False, "error_code": "MISSING_ORCHESTRATOR"}
            return self._remember_report(run_workflow_offline_pc(orchestrator=orchestrator, actor=actor, device_id=self.device_id).to_dict())
        return {"ok": False, "error_code": "UNKNOWN_WORKFLOW", "message": f"Unknown workflow: {name}"}

    def run_nl_computer_command(self, text: str) -> Optional[dict[str, Any]]:
        """Handle explicit, safe natural-language Hinglish/English computer-use actions (zero LLM calls)."""
        import re
        import uuid

        raw = (text or "").strip()
        low = raw.casefold()

        # Stop / emergency cancel
        if re.search(r"(?i)^(ruko\s+jarvis|stop\s+jarvis|jarvis\s+ruko|ruko|stop)$", raw):
            c = self.cancel_all("NL_USER_STOP")
            return {"ok": True, "reply": f"Ruk gaya. Active computer-use actions cancel kar diye gaye (signal {c['signal_latency_ms']} ms).", "provenance": "computer_use_cancel", "semantic_state": "CANCELLED", "data": c}

        # Previous action result
        if re.search(r"(?i)(pichhle\s+action\s+ka\s+result|last\s+action\s+result|last\s+computer\s+action)", raw):
            if not self.last_report:
                return {"ok": True, "reply": "Abhi tak koi verified computer-use action run nahi hua hai.", "provenance": "computer_use_status", "semantic_state": "RESPONSE_READY"}
            r = self.last_report
            return {"ok": True, "reply": f"Pichhla action '{r['workflow_id']}' → state={r['state']}, passed={r['passed']}, time={r['total_ms']} ms. {r['summary']}", "provenance": "computer_use_evidence", "semantic_state": "VERIFIED_COMPLETE" if r["passed"] else "RESPONSE_READY", "data": r}

        # Calculator 458 multiply 24 (real UIA GUI!)
        m_calc = re.search(r"(?i)calculator\s+kholo\s+aur\s+(\d+)\s*(multiply|x|\*|×|plus|\+|divide|/|÷)\s*(\d+)", raw)
        if m_calc:
            a, op_word, b = int(m_calc.group(1)), m_calc.group(2).lower(), int(m_calc.group(3))
            op = "*" if op_word in {"multiply", "x", "*", "×"} else ("+" if op_word in {"plus", "+"} else "/")
            rep = self._remember_report(run_real_calculator_workflow(cancel=self.cancellation, device_id=self.device_id, single_expression=(a, op, b), run_full_suite=False).to_dict())
            ok = rep["state"] == "completed"
            det = (rep.get("evidence") or {}).get("details") or {}
            case = (det.get("cases") or [{}])[0]
            msg = (
                f"Real Windows Calculator GUI par {a} {op} {b} verify hua: {case.get('displayed')} ({case.get('presses', '?')} UIA button presses)."
                if ok
                else f"Real Calculator GUI blocked/failed ({rep.get('error_code')}): {rep.get('message')}"
            )
            return {"ok": ok, "reply": msg, "provenance": "real_calculator_uia", "semantic_state": "VERIFIED_COMPLETE" if ok else ("BLOCKED" if rep["state"] == "blocked" else "FAILED"), "data": rep}

        # Open official Python documentation in isolated Playwright
        if re.search(r"(?i)(official\s+python\s+documentation|python\s+docs\s+kholo|python\s+documentation\s+kholo)", raw):
            rep = self.run_workflow("public_docs_browser")
            ok = rep["state"] == "completed"
            det = (rep.get("evidence") or {}).get("details") or {}
            msg = (
                f"Isolated Playwright mein official Python docs open & verify hue: '{det.get('page_title')}' → '{det.get('followed_title')}' (read-only, tabs verified)."
                if ok
                else f"Python docs open nahi ho saka ({rep.get('error_code')}): {rep.get('message')}"
            )
            return {"ok": ok, "reply": msg, "provenance": "public_docs_browser", "semantic_state": "VERIFIED_COMPLETE" if ok else "BLOCKED", "data": rep}

        # Current approved page title
        if re.search(r"(?i)(current\s+approved\s+page\s+ka\s+title|approved\s+page\s+title)", raw):
            t = self.nl_context.get("last_approved_page_title")
            if not t:
                return {"ok": False, "reply": "Abhi koi approved browser page open/recorded nahi hai.", "provenance": "computer_use_context", "semantic_state": "RESPONSE_READY"}
            return {"ok": True, "reply": f"Current approved page ka verified title: '{t}' ({self.nl_context.get('last_approved_page_url')}).", "provenance": "computer_use_context", "semantic_state": "RESPONSE_READY"}

        # Controls of approved window
        if re.search(r"(?i)(approved\s+window\s+ke\s+available\s+controls|available\s+controls\s+batao)", raw):
            wins = [w for w in self.windows.list_safe_windows(max_items=20) if not w["protected"]]
            if not wins:
                return {"ok": False, "reply": "Koi safe non-protected approved window abhi visible nahi hai.", "provenance": "window_inspector", "semantic_state": "BLOCKED"}
            target_h = self.nl_context.get("last_approved_hwnd") or wins[0]["hwnd"]
            if not any(w["hwnd"] == target_h for w in wins):
                target_h = wins[0]["hwnd"]
            ctrl = self.windows.enumerate_controls(target_h, max_controls=15)
            if not ctrl.get("ok"):
                return {"ok": False, "reply": f"Controls blocked/failed: {ctrl.get('error_code')}", "provenance": "window_inspector", "semantic_state": "BLOCKED"}
            roles = ", ".join(f"{c['role']}({c['name'][:18] or c['class_name']})" for c in ctrl.get("controls", [])[:6]) or "none exposed"
            return {"ok": True, "reply": f"Window '{ctrl.get('title')}' mein {ctrl.get('count')} safe control(s) mile: {roles}.", "provenance": "window_inspector", "semantic_state": "RESPONSE_READY", "data": ctrl}

        # Step 1: Jarvis Notepad kholo
        if re.search(r"(?i)(jarvis\s+notepad\s+kholo|^notepad\s+kholo$)", raw):
            self.nl_context["active_app"] = "notepad"
            return {"ok": True, "reply": "Notepad QA context active hai. Ab bolo 'Ek nayi QA file banao', phir 'Ismein Hello Raj likho', phir save & verify.", "provenance": "computer_use_context", "semantic_state": "RESPONSE_READY", "data": {"active_app": "notepad"}}

        # Step 2: Ek nayi QA file banao
        if re.search(r"(?i)(ek\s+nayi\s+qa\s+file\s+banao|nayi\s+qa\s+file\s+banao|new\s+qa\s+file)", raw):
            fname = f"nl_qa_{uuid.uuid4().hex[:6]}.txt"
            self.nl_context["active_file"] = fname
            self.nl_context["active_text"] = ""
            res = self.files.create_file(fname, "", overwrite=False)
            return {"ok": bool(res.get("ok")), "reply": f"Approved QA folder mein nayi file '{fname}' ban gayi hai.", "provenance": "scoped_files", "semantic_state": "VERIFIED_COMPLETE" if res.get("ok") else "FAILED", "data": res}

        # Step 3: Ismein <text> likho
        m_write = re.search(r"(?i)ismein\s+(.+?)\s+likho", raw)
        if m_write:
            if not self.nl_context.get("active_file") and self.nl_context.get("active_app") != "notepad":
                return {"ok": False, "reply": "Pehle context clear karo — 'Jarvis Notepad kholo' ya 'Ek nayi QA file banao'.", "provenance": "computer_use_context", "semantic_state": "BLOCKED"}
            self.nl_context["active_text"] = m_write.group(1).strip()
            return {"ok": True, "reply": f"QA buffer mein '{self.nl_context['active_text']}' set ho gaya. Save karne ke liye bolo 'Isko approved test folder mein save karo'.", "provenance": "computer_use_context", "semantic_state": "RESPONSE_READY"}

        # Step 4: Isko approved test folder mein save karo
        if re.search(r"(?i)(approved\s+test\s+folder\s+mein\s+save\s+karo|isko\s+save\s+karo)", raw):
            marker = self.nl_context.get("active_text")
            if not marker:
                return {"ok": False, "reply": "Save karne ke liye buffer mein koi text nahi hai. Pehle 'Ismein Hello Raj likho' bolo.", "provenance": "computer_use_context", "semantic_state": "BLOCKED"}
            rep = self.run_workflow("real_notepad", marker_text=marker)
            ok = rep["state"] == "completed"
            det = (rep.get("evidence") or {}).get("details") or {}
            msg = (
                f"Real Microsoft Notepad mein '{marker}' likhkar '{det.get('file')}' save, reopen & SHA-256 ({str(det.get('sha256',''))[:10]}) verify ho gaya!"
                if ok
                else f"Real Notepad save blocked/failed ({rep.get('error_code')}): {rep.get('message')}"
            )
            return {"ok": ok, "reply": msg, "provenance": "real_notepad_uia", "semantic_state": "VERIFIED_COMPLETE" if ok else ("BLOCKED" if rep["state"] == "blocked" else "FAILED"), "data": rep}

        # Step 5: Saved text verify karo
        if re.search(r"(?i)(saved\s+text\s+verify\s+karo|file\s+verify\s+karo)", raw):
            saved_f = self.nl_context.get("last_saved_file")
            marker = self.nl_context.get("active_text")
            if not saved_f or not marker:
                return {"ok": False, "reply": "Koi saved QA file context mein nahi mili.", "provenance": "scoped_files", "semantic_state": "BLOCKED"}
            ver = self.files.verify_content(saved_f, marker)
            ok = bool(ver.get("ok"))
            return {"ok": ok, "reply": f"Verified '{saved_f}': match={ok}, sha256={str(ver.get('sha256',''))[:12]}." if ok else f"Verify fail hua: {ver}", "provenance": "scoped_files_verifier", "semantic_state": "VERIFIED_COMPLETE" if ok else "FAILED", "data": ver}

        return None
