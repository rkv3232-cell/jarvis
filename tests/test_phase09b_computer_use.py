"""Phase 09B tests (JARVIS v1.0.0-rc3):
Unified ComputerUseService, ScopedFileOps (path traversal/DB block/SHA-256), ScreenPrivacyGuard
(Aadhaar/banking/password/OTP earliest-boundary block, continuous capture OFF, cloud vision consent),
ActionCancellationController (<50ms signal latency), real Workflows A-E (Editor, Calc 458*24,
Playwright local QA site with table+modal, Screen Vision before/after diff+discard, Offline PC),
and Bearer-authenticated /api/computer/* endpoints.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from computer_use.cancellation import ActionCancellationController
from computer_use.scoped_files import ScopedFileOps
from computer_use.screen_privacy import evaluate_capture_target, evaluate_cloud_vision_egress, is_protected_target
from computer_use.service import ComputerUseService
from core.api import create_app


def test_screen_privacy_guard_blocks_protected_targets_and_continuous_capture() -> None:
    # Protected metadata matches blocked at earliest boundary
    for title, proc in [
        ("Aadhaar UCL Enrollment Client", "ucl.exe"),
        ("HDFC NetBanking Login", "chrome.exe"),
        ("Bitwarden Password Vault", "bitwarden.exe"),
        ("Enter OTP verification code", "msedge.exe"),
        ("UPI Checkout Payment", "app.exe"),
        ("provider_secrets.dpapi - Notepad", "notepad.exe"),
    ]:
        blocked, _ = is_protected_target(title, proc)
        assert blocked is True, f"Expected protected block for {title}/{proc}"
        dec = evaluate_capture_target(window_title=title, process_name=proc, explicit_window_selected=True)
        assert dec.allowed is False and dec.code == "PROTECTED_TARGET_BLOCKED"

    # Continuous capture permanently locked OFF
    dec_cont = evaluate_capture_target(window_title="Safe QA Window", explicit_window_selected=True, one_shot_only=False)
    assert dec_cont.allowed is False and dec_cont.code == "CONTINUOUS_CAPTURE_LOCKED_OFF"

    # Explicit window required (no silent full desktop dump)
    dec_desk = evaluate_capture_target(window_title="Safe QA Window", explicit_window_selected=False)
    assert dec_desk.allowed is False and dec_desk.code == "EXPLICIT_TARGET_REQUIRED"

    # Safe one-shot local capture allowed; cloud vision still blocked without separate consent & preview!
    dec_ok = evaluate_capture_target(window_title="JARVIS QA Window", process_name="python.exe", explicit_window_selected=True)
    assert dec_ok.allowed is True and dec_ok.cloud_upload_allowed is False
    cv1 = evaluate_cloud_vision_egress(window_title="JARVIS QA Window", explicit_vision_consent=False, preview_approved=False)
    assert cv1.allowed is False and cv1.code == "VISION_CONSENT_REQUIRED"
    cv2 = evaluate_cloud_vision_egress(window_title="JARVIS QA Window", explicit_vision_consent=True, preview_approved=False)
    assert cv2.allowed is False and cv2.code == "FRAME_PREVIEW_APPROVAL_REQUIRED"
    cv3 = evaluate_cloud_vision_egress(window_title="JARVIS QA Window", explicit_vision_consent=True, preview_approved=True, verified_zero_cost_vision_provider=False)
    assert cv3.allowed is False and cv3.code == "CLOUD_VISION_PROVIDER_BLOCKED"


def test_scoped_file_ops_containment_and_hashes() -> None:
    with tempfile.TemporaryDirectory() as td:
        ops = ScopedFileOps(Path(td) / "ws")
        assert ops.create_folder("notes")["ok"] is True
        c = ops.create_file("notes/a.txt", "hello world")
        assert c["ok"] is True and len(c["sha256"]) == 64
        # Refuse overwrite by default
        assert ops.create_file("notes/a.txt", "overwrite")["ok"] is False
        assert ops.append_file("notes/a.txt", "!")["ok"] is True
        assert ops.verify_content("notes/a.txt", "hello world!")["ok"] is True
        sa = ops.save_as("notes/a.txt", "notes/b.txt")
        assert sa["ok"] is True and ops.compare_hashes("notes/a.txt", "notes/b.txt")["identical"] is True
        assert ops.list_dir("notes")["count"] == 2
        # Block traversal, absolute paths, and DB/credential extensions
        for bad in ("../escape.txt", "C:/Windows/win.ini", "data.db", "secret.dpapi", "app.env"):
            with pytest.raises(ValueError):
                ops.create_file(bad, "x")


def test_cancellation_controller_latency_and_stale_generation() -> None:
    cc = ActionCancellationController()
    g1, ev1 = cc.begin_action()
    assert cc.is_cancelled(g1, ev1) is False
    res = cc.cancel_all("EMERGENCY_STOP")
    assert res["ok"] is True
    assert float(res["signal_latency_ms"]) < 50.0
    assert cc.is_cancelled(g1, ev1) is True
    g2, ev2 = cc.begin_action()
    assert cc.is_cancelled(g1, ev1) is True
    assert cc.is_cancelled(g2, ev2) is False


@pytest.mark.skipif(os.name != "nt", reason="Windows real workflows require Windows OS")
def test_real_workflows_a_b_c_d_e_via_api() -> None:
    with tempfile.TemporaryDirectory() as td:
        token = "TOK_SYNTH_P09B_API"
        app = create_app(repo_root=REPO_ROOT, data_dir=Path(td), auth_token=token, register_local_device=True, enable_scheduler_worker=False)
        hdrs = {"Authorization": f"Bearer {token}"}
        with TestClient(app) as client:
            assert client.get("/api/version").json()["version"] == "1.0.0-rc3"
            assert client.get("/api/computer/status").status_code == 401

            st = client.get("/api/computer/status", headers=hdrs).json()
            assert st["continuous_screen_capture"] is False
            assert st["cloud_vision_status"] == "BLOCKED"
            assert st["external"]["opensky_runtime_status"] == "TEMPLATE_ONLY_MISSING_CHECKOUT"

            tel = client.get("/api/computer/telemetry", headers=hdrs).json()
            assert tel["ok"] is True and tel["ram_total_gb"] > 0

            # Workflow A: Real external Win32 QA editor -> enter marker -> save -> SHA-256 verify -> close
            wfa = client.post("/api/computer/workflows/run", headers=hdrs, json={"name": "workflow_a"}).json()
            assert wfa["state"] == "completed" and wfa["evidence"]["passed"] is True

            # Workflow B: Calculator 458 * 24 = 10992 (preserves user session honestly)
            wfb = client.post("/api/computer/workflows/run", headers=hdrs, json={"name": "workflow_b"}).json()
            assert wfb["state"] == "completed" and wfb["evidence"]["details"]["computed"] == 10992

            # Workflow C: Isolated Playwright QA site (heading, table, form, delayed element, modal)
            wfc = client.post("/api/computer/workflows/run", headers=hdrs, json={"name": "workflow_c"}).json()
            assert wfc["state"] == "completed" and wfc["evidence"]["passed"] is True
            assert wfc["evidence"]["details"]["modal_ok"] is True
            assert wfc["evidence"]["details"]["table_rows"] >= 3

            # Workflow D: Real one-shot QA window capture before/after diff + privacy block + discard
            wfd = client.post("/api/computer/workflows/run", headers=hdrs, json={"name": "workflow_d"}).json()
            assert wfd["state"] == "completed" and wfd["evidence"]["passed"] is True
            assert wfd["evidence"]["details"]["changed_pixel_pct"] > 50.0

            # Workflow E: Offline PC -> zero local fallback -> blocked/cancelled (never executes)
            wfe = client.post("/api/computer/workflows/run", headers=hdrs, json={"name": "workflow_e"}).json()
            assert wfe["state"] == "completed" and wfe["evidence"]["passed"] is True
            assert wfe["evidence"]["details"]["never_executes"] is True

            # Scoped files endpoint rejects traversal
            bad_f = client.post("/api/computer/files", headers=hdrs, json={"op": "create_file", "path": "../evil.txt", "content": "x"})
            assert bad_f.status_code == 400

            # Emergency cancel endpoint <50ms signal
            cn = client.post("/api/computer/cancel", headers=hdrs).json()
            assert cn["ok"] is True and float(cn["signal_latency_ms"]) < 50.0
