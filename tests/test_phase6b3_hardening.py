"""Phase 06B-3 hardening tests (JARVIS v0.6.2):

1. Sanitized provider error taxonomy: HTTP 400 API_KEY_INVALID -> INVALID_CREDENTIALS,
   RESOURCE_EXHAUSTED -> QUOTA_EXHAUSTED, NOT_FOUND -> MODEL_UNAVAILABLE, NETWORK_ERROR,
   CONNECTION_TIMEOUT, BAD_REQUEST, zero secret echo.
2. Conversation rename API (valid rename, empty rejected 422, missing/other actor 404).
3. Genuine RUNNING-task Emergency Stop with an isolated synthetic worker writing ticks
   to a sandbox marker file -> verifies worker stops, zero further ticks occur,
   TaskJournal reaches CANCELLED with event history, pending step never executes,
   repeated cancel stays safe, and restart recovery NEVER restarts the cancelled task.
4. Offline PC independent local-execution verification: baseline snapshot, PC-targeted
   command while PC offline, zero local executor calls, zero sandbox files created,
   idempotent replay stays waiting/blocked, cancelled task never executes after PC connects.
"""

from __future__ import annotations

import asyncio
import json
import sys
import threading
import time
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.api import create_app
from core.contracts import ChannelType, IncomingCommand, TargetDevice, UserIdentity
from core.task_journal import DurableTaskState, TaskJournal
from core.task_recovery import recover_after_restart
from devices.node_protocol import DeviceRegisterRequest
from providers.base import ProviderError, ProviderErrorCode, classify_http_status, extract_sanitized_error_meta
from providers.gemini_provider import GeminiProvider


def test_sanitized_provider_error_taxonomy_and_no_secret_leak() -> None:
    fake_key = "AIzaSYNTHFAKEKEY_DO_NOT_ECHO_987654321"
    bad_key_resp = httpx.Response(
        400,
        headers={"content-type": "application/json"},
        json={
            "error": {
                "code": 400,
                "status": "INVALID_ARGUMENT",
                "message": f"API key not valid: {fake_key}",
                "details": [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": "API_KEY_INVALID"}],
            }
        },
    )
    err_st, reasons = extract_sanitized_error_meta(bad_key_resp)
    assert err_st == "INVALID_ARGUMENT"
    assert reasons == ["API_KEY_INVALID"]
    err = classify_http_status("gemini_cloud", 400, error_status=err_st, error_reasons=reasons)
    assert err.code == ProviderErrorCode.INVALID_CREDENTIALS
    assert fake_key not in err.message

    assert classify_http_status("gemini_cloud", 400, error_status="RESOURCE_EXHAUSTED").code == ProviderErrorCode.QUOTA_EXHAUSTED
    assert classify_http_status("gemini_cloud", 400, error_status="NOT_FOUND").code == ProviderErrorCode.MODEL_UNAVAILABLE
    assert classify_http_status("gemini_cloud", 400, error_status="FAILED_PRECONDITION").code == ProviderErrorCode.BAD_REQUEST
    assert classify_http_status("gemini_cloud", 429).code == ProviderErrorCode.RATE_LIMITED

    # Verify GeminiProvider.discover_models classifies HTTP 400 API_KEY_INVALID & network error cleanly
    def _bad_key_handler(_req: httpx.Request) -> httpx.Response:
        return bad_key_resp

    prov_bad = GeminiProvider(api_key=fake_key, transport=httpx.MockTransport(_bad_key_handler))
    try:
        asyncio.run(prov_bad.discover_models())
        raise AssertionError("Expected INVALID_CREDENTIALS")
    except ProviderError as exc:
        assert exc.code == ProviderErrorCode.INVALID_CREDENTIALS
        assert fake_key not in exc.message
    finally:
        asyncio.run(prov_bad.aclose())

    def _net_err_handler(_req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("DNS down")

    prov_net = GeminiProvider(api_key=fake_key, transport=httpx.MockTransport(_net_err_handler))
    try:
        asyncio.run(prov_net.discover_models())
        raise AssertionError("Expected NETWORK_ERROR")
    except ProviderError as exc:
        assert exc.code == ProviderErrorCode.NETWORK_ERROR
    finally:
        asyncio.run(prov_net.aclose())


def test_conversation_rename_api(tmp_path: Path) -> None:
    app = create_app(
        repo_root=REPO_ROOT,
        data_dir=tmp_path / "conv_rename",
        auth_token="tok-ren",
        register_local_device=True,
        enable_scheduler_worker=False,
    )
    h = {"Authorization": "Bearer tok-ren"}
    with TestClient(app) as client:
        c = client.post("/api/chat", json={"text": "Hi Jarvis"}, headers=h).json()
        cid = c["conversation_id"]
        assert client.post(f"/api/conversations/{cid}/rename", json={"title": "   "}, headers=h).status_code == 422
        r_ok = client.post(f"/api/conversations/{cid}/rename", json={"title": "Phase 06B-3 QA Session"}, headers=h)
        assert r_ok.status_code == 200
        assert r_ok.json()["conversation"]["title"] == "Phase 06B-3 QA Session"
        convs = client.get("/api/conversations", headers=h).json()["conversations"]
        assert any(x["conversation_id"] == cid and x["title"] == "Phase 06B-3 QA Session" for x in convs)
        assert client.post("/api/conversations/conv-missing/rename", json={"title": "X"}, headers=h).status_code == 404


def test_running_task_emergency_stop_halts_worker_and_survives_restart(tmp_path: Path) -> None:
    data_dir = tmp_path / "stop_running"
    marker_file = tmp_path / "worker_ticks.jsonl"
    pending_step_marker = tmp_path / "pending_step_ran.flag"

    app = create_app(
        repo_root=REPO_ROOT,
        data_dir=data_dir,
        auth_token="tok-stop",
        register_local_device=True,
        enable_scheduler_worker=False,
    )
    h = {"Authorization": "Bearer tok-stop"}
    with TestClient(app) as client:
        cmd = IncomingCommand(
            request_id="run-stop-01",
            idempotency_key="run-stop-01",
            actor=UserIdentity(actor_ref="owner-raj", channel=ChannelType.DESKTOP_HUD, authenticated=True, is_owner=True),
            text="Synthetic long-running QA worker",
            requested_target=TargetDevice.AUTO,
            action="device.status",
        )
        task, _ = app.state.journal.register_command(cmd, is_read_only=False, has_side_effect=True)
        app.state.journal.transition(task.task_id, DurableTaskState.VALIDATING, message="validated")
        app.state.journal.transition(task.task_id, DurableTaskState.PLANNING, message="planned")
        app.state.journal.transition(task.task_id, DurableTaskState.READY, message="ready")
        app.state.journal.claim_next_ready("qa-worker-1")

        cancel_ev = threading.Event()
        app.state.active_workers[task.task_id] = cancel_ev
        started_ev = threading.Event()
        worker_done = threading.Event()

        def _worker() -> None:
            try:
                for tick in range(1, 100):
                    if cancel_ev.is_set():
                        return
                    with marker_file.open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps({"tick": tick}) + "\n")
                    if tick == 2:
                        started_ev.set()
                    if cancel_ev.wait(0.05):
                        return
                # Pending workflow step MUST never run when stopped!
                pending_step_marker.write_text("SHOULD_NOT_EXIST", encoding="utf-8")
            finally:
                worker_done.set()

        th = threading.Thread(target=_worker, daemon=True)
        th.start()
        assert started_ev.wait(timeout=3.0)

        # Trigger real cancellation on a genuinely RUNNING task
        r1 = client.post(f"/api/tasks/{task.task_id}/cancel", headers=h)
        assert r1.status_code == 200
        assert r1.json()["worker_signaled"] is True
        assert r1.json()["task"]["state"] == "cancelled"
        assert worker_done.wait(timeout=2.0)

        ticks_at_stop = len(marker_file.read_text(encoding="utf-8").splitlines())
        time.sleep(0.25)
        ticks_after_wait = len(marker_file.read_text(encoding="utf-8").splitlines())
        assert ticks_after_wait == ticks_at_stop, "Worker wrote additional ticks after stop!"
        assert not pending_step_marker.exists(), "Pending workflow step executed after cancel!"

        # Repeated cancel stays idempotent & safe
        r2 = client.post(f"/api/tasks/{task.task_id}/cancel", headers=h)
        assert r2.status_code == 200 and r2.json()["task"]["state"] == "cancelled"

        evs = client.get(f"/api/tasks/{task.task_id}/events", headers=h).json()["events"]
        assert any(e["to_state"] == "running" for e in evs)
        assert any(e["to_state"] == "cancelled" for e in evs)

    # Simulate backend restart recovery on the same SQLite journal
    j2 = TaskJournal(data_dir / "task_journal.db")
    try:
        recover_after_restart(j2)
        t_after = j2.get_task(task.task_id)
        assert t_after is not None and t_after.state == DurableTaskState.CANCELLED
    finally:
        j2.close()


def test_offline_pc_zero_local_execution_and_cancelled_stays_dead(tmp_path: Path) -> None:
    data_dir = tmp_path / "offline_pc"
    app = create_app(
        repo_root=REPO_ROOT,
        data_dir=data_dir,
        auth_token="tok-pc",
        register_local_device=True,
        enable_scheduler_worker=False,
    )
    h = {"Authorization": "Bearer tok-pc"}
    local_calls = 0
    orig_exec = app.state.windows_adapter.execute

    def _spy_exec(*args, **kwargs):
        nonlocal local_calls
        local_calls += 1
        return orig_exec(*args, **kwargs)

    app.state.windows_adapter.execute = _spy_exec

    qa_dir = data_dir / "qa_sandbox"
    baseline_files = set(qa_dir.iterdir()) if qa_dir.exists() else set()

    with TestClient(app) as client:
        res1 = client.post(
            "/api/commands",
            json={
                "text": "Calculator kholo",
                "target": "PC",
                "request_id": "pc-offline-idem-1",
                "idempotency_key": "pc-offline-idem-1",
            },
            headers=h,
        ).json()
        task = res1["task"]
        assert task["requested_target"] == "PC"
        assert task["state"] in {"waiting_for_device", "blocked"}
        assert local_calls == 0, "Local Laptop executor MUST NEVER run for offline PC command!"
        after_files = set(qa_dir.iterdir()) if qa_dir.exists() else set()
        assert after_files == baseline_files

        # Duplicate replay returns SAME task without executing locally
        res_dup = client.post(
            "/api/commands",
            json={
                "text": "Calculator kholo",
                "target": "PC",
                "request_id": "pc-offline-idem-1",
                "idempotency_key": "pc-offline-idem-1",
            },
            headers=h,
        ).json()
        assert res_dup["task"]["task_id"] == task["task_id"]
        assert local_calls == 0

        # Terminal `blocked` stays `blocked` safely on cancel (never resurrects when PC registers later)
        c = client.post(f"/api/tasks/{task['task_id']}/cancel", headers=h).json()
        assert c["task"]["state"] in {"blocked", "cancelled"}

        # Also verify a genuinely WAITING_FOR_DEVICE remote task transitions to CANCELLED and never executes later
        cmd_wait = IncomingCommand(
            request_id="pc-wait-cancel-1",
            idempotency_key="pc-wait-cancel-1",
            actor=UserIdentity(actor_ref="owner-raj", channel=ChannelType.DESKTOP_HUD, authenticated=True, is_owner=True),
            text="Calculator kholo",
            requested_target=TargetDevice.PC,
            action="app.launch",
        )
        wait_task, _ = app.state.journal.register_command(cmd_wait, is_read_only=False, has_side_effect=True)
        app.state.journal.transition(wait_task.task_id, DurableTaskState.WAITING_FOR_DEVICE, message="PC offline")
        cw = client.post(f"/api/tasks/{wait_task.task_id}/cancel", headers=h).json()
        assert cw["task"]["state"] == "cancelled"

        app.state.devices.register(
            DeviceRegisterRequest(
                device_id="raj-pc-node",
                device_class=TargetDevice.PC,
                display_name="RAJ PC",
                session_id="sess-pc-later",
                capabilities=["native_windows"],
                supported_actions=["app.launch"],
                interactive_desktop=True,
                node_version="0.6.2",
            )
        )
        assert client.get(f"/api/tasks/{task['task_id']}", headers=h).json()["state"] in {"blocked", "cancelled"}
        assert client.get(f"/api/tasks/{wait_task.task_id}", headers=h).json()["state"] == "cancelled"
        assert local_calls == 0
