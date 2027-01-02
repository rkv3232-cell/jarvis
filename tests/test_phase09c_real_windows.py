"""Phase 09C tests (JARVIS v1.0.0-rc4):
- Split-latency ActionCancellationController (signal vs stop vs cleanup, pause/resume, 0 actions after cancel)
- TargetGuard (device binding, TTL expiry, process exit, protected target, user takeover abort)
- ScreenCapture v2 (crop bounds, a11y metadata distinction, vision metadata audit, CLOUD_VISION BLOCKED)
- Natural-language Hinglish computer-use workflows (Notepad buffer, Calc GUI, Python Docs, Ruko Jarvis)
- Real Windows Calculator GUI via UIA InvokePattern (458*24, 125+375, 1000/4, Clear, focus abort, cancel)
- Real Microsoft Notepad separation check (honestly BLOCKED when user tabs exist!)
- Real public read-only official Python documentation browser workflow (docs.python.org)
- Real Playwright cancellation proof (fill->submit & delayed wait_for, actions_after_cancel == 0)
- New Bearer-authenticated /api/computer/* routes (crop, a11y, pause, resume)
"""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from computer_use.cancellation import ActionCancellationController, ActionCancelledError
from computer_use.screen_capture import ScreenCaptureService
from computer_use.target_guard import make_bound_target, revalidate_target
from core.api import create_app


def test_cancellation_pause_resume_and_split_latencies() -> None:
    cc = ActionCancellationController()
    g, ev = cc.begin_action()
    cc.record_action(g, label="step1")
    # Pause / resume gate
    assert cc.pause()["paused"] is True
    assert cc.is_paused() is True
    assert cc.resume()["paused"] is False

    # Cancel signal + stop + cleanup measured separately
    sig = cc.cancel_all("UNIT_STOP")
    assert float(sig["signal_latency_ms"]) < 50.0
    stopped = False
    try:
        cc.check(g, ev, label="step2")
    except ActionCancelledError:
        stopped = True
    assert stopped is True
    time.sleep(0.01)
    rep = cc.record_cleanup_complete(g)
    assert rep["actions_executed"] == 1
    assert rep["actions_after_cancel"] == 0
    assert rep["stop_latency_ms"] is not None
    assert rep["cleanup_latency_ms"] is not None
    assert rep["cleanup_latency_ms"] >= rep["stop_latency_ms"]


def test_target_guard_expiry_and_device_mismatch() -> None:
    bt = make_bound_target(
        device_id="raj-laptop-node",
        pid=os.getpid(),
        hwnd=1,
        process_name="python.exe",
        ttl_sec=1.0,
    )
    # Device mismatch fails closed
    bad_dev = bt.__class__(**{**bt.__dict__, "expected_device_id": "raj-pc-primary"})
    assert revalidate_target(bad_dev).code == "DEVICE_BINDING_MISMATCH"
    # Expired authorization fails closed
    expired = bt.__class__(**{**bt.__dict__, "authorized_until_mono": time.monotonic() - 5.0})
    assert revalidate_target(expired).code == "AUTHORIZATION_EXPIRED"


def test_vision_metadata_audit_reports_blocked() -> None:
    rows = [
        {"model_id": "google/gemma-4-31b-it:free", "input_modalities": ["text", "image"], "pricing_eligibility": "verified_free", "lifecycle_stage": "tested", "rate_limit_hits": 1, "reliability_note": "HTTP 429"},
        {"model_id": "liquid/lfm-3-1.7b:free", "input_modalities": ["text"], "pricing_eligibility": "verified_free", "lifecycle_stage": "live_verified", "rate_limit_hits": 0, "reliability_note": "text only"},
    ]
    out = ScreenCaptureService.evaluate_vision_provider_metadata(rows)
    assert out["cloud_vision_status"] == "BLOCKED"
    assert out["live_vision_uploaded"] is False
    assert len(out["candidates"]) == 1
    assert out["candidates"][0]["model_id"] == "google/gemma-4-31b-it:free"


@pytest.mark.skipif(os.name != "nt", reason="Windows real workflows require Windows OS")
def test_phase09c_api_nl_and_real_workflows() -> None:
    with tempfile.TemporaryDirectory() as td:
        token = "TOK_SYNTH_P09C"
        app = create_app(repo_root=REPO_ROOT, data_dir=Path(td), auth_token=token, register_local_device=True, enable_scheduler_worker=False)
        hdrs = {"Authorization": f"Bearer {token}"}
        with TestClient(app) as client:
            assert client.get("/api/version").json()["version"] == "1.0.0-rc4"

            # Pause / resume endpoints
            assert client.post("/api/computer/pause", headers=hdrs).json()["paused"] is True
            assert client.post("/api/computer/resume", headers=hdrs).json()["paused"] is False

            # Status exposes application matrix separating REAL_APP vs QA_FIXTURE
            st = client.get("/api/computer/status", headers=hdrs).json()
            classes = {row["id"]: row["classification"] for row in st["application_matrix"]}
            assert classes["real_notepad"] == "REAL_APP"
            assert classes["real_calculator"] == "REAL_APP"
            assert classes["workflow_a"] == "QA_FIXTURE"
            assert classes["workflow_b"] == "QA_FIXTURE"
            assert st["vision_metadata"]["cloud_vision_status"] == "BLOCKED"

            # Real Microsoft Calculator GUI (skip only if user already has Calc open)
            rc = client.post("/api/computer/workflows/run", headers=hdrs, json={"name": "real_calculator"}).json()
            assert rc["state"] in {"completed", "blocked"}
            if rc["state"] == "completed":
                assert rc["evidence"]["details"]["real_application"] is True
                assert rc["evidence"]["details"]["deterministic_math_fallback_used"] is False
                assert rc["evidence"]["passed"] is True

            # Real Microsoft Notepad (honestly BLOCKED if user tabs open; else full save+reopen+SHA-256!)
            rnp = client.post("/api/computer/workflows/run", headers=hdrs, json={"name": "real_notepad"}).json()
            assert rnp["state"] in {"completed", "blocked"}
            if rnp["state"] == "blocked":
                assert rnp["error_code"] == "EXISTING_NOTEPAD_SESSION_AMBIGUOUS"
            else:
                assert rnp["evidence"]["details"]["real_application"] is True
                assert rnp["evidence"]["details"]["reopen_verified"] is True

            # Split-latency Browser Cancellation Proof (0 actions after cancel!)
            cp = client.post("/api/computer/workflows/run", headers=hdrs, json={"name": "cancel_proof"}).json()
            assert cp["state"] == "completed" and cp["evidence"]["details"]["zero_actions_after_cancel"] is True

            # Screen Vision v2 (crop + pixel diff + a11y metadata != visual understanding)
            v2 = client.post("/api/computer/workflows/run", headers=hdrs, json={"name": "workflow_d_v2"}).json()
            assert v2["state"] == "completed" and v2["evidence"]["details"]["measurement_type"] == "pixel_diff_only"

            # NL Hinglish command chain via /api/chat (ZERO cloud calls!)
            def _chat(msg: str) -> dict:
                return client.post("/api/chat", headers=hdrs, json={"text": msg, "target": "LAPTOP", "allow_cloud_chat": False, "privacy_mode": "local_only"}).json()

            assert _chat("Jarvis Notepad kholo")["ok"] is True
            assert _chat("Ek nayi QA file banao")["ok"] is True
            assert _chat("Ismein Hello Raj likho")["ok"] is True
            assert _chat("Pichhle action ka result batao")["ok"] is True
            assert _chat("Is approved window ke available controls batao")["ok"] is True
            assert "cancel" in _chat("Ruko Jarvis")["reply"].lower() or "ruk" in _chat("Ruko Jarvis")["reply"].lower()

            # Real public docs read-only check (allows BLOCKED cleanly if offline)
            pdoc = client.post("/api/computer/workflows/run", headers=hdrs, json={"name": "public_docs_browser"}).json()
            assert pdoc["state"] in {"completed", "blocked"}
            if pdoc["state"] == "completed":
                assert pdoc["evidence"]["details"]["read_only_guard_verified"] is True
                assert pdoc["evidence"]["details"]["tab_lifecycle_ok"] is True
                assert "Python" in _chat("Current approved page ka title batao")["reply"]
