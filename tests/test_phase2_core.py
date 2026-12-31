"""Comprehensive isolated & cross-process tests for Prompt 02 JARVIS Core."""

from __future__ import annotations

import concurrent.futures
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from adapters.native_windows import NativeWindowsAdapter
from core.api import create_app
from core.contracts import (
    ChannelType,
    IncomingCommand,
    TargetDevice,
    UserIdentity,
    VerificationEvidence,
)
from core.idempotency import IdempotencyConflictError
from core.orchestrator import CommandOrchestrator, classify_deterministic_intent
from core.policy_engine import PolicyEngine
from core.skill_registry import SkillRegistry
from core.task_journal import (
    DurableTaskState,
    InvalidStateTransitionError,
    JournalVerificationError,
    SCHEMA_VERSION,
    TaskJournal,
)
from core.task_recovery import recover_after_restart
from devices.device_registry import DeviceRegistry
from devices.heartbeat import ConnectionState
from devices.node_protocol import (
    DeviceRegisterRequest,
    DeviceTelemetry,
    HeartbeatRequest,
    TaskResponseEnvelope,
    validate_task_response,
)
from devices.target_resolver import resolve_device_target
from memory.app_memory import AppMemoryStore


def _owner(channel: ChannelType = ChannelType.DESKTOP_HUD) -> UserIdentity:
    return UserIdentity(actor_ref="owner-raj", channel=channel, authenticated=True, is_owner=True)


def _cmd(text: str, key: str = "idem-1", target: TargetDevice = TargetDevice.AUTO, action: str = "device.status") -> IncomingCommand:
    return IncomingCommand(
        request_id=f"req-{key}",
        idempotency_key=key,
        actor=_owner(),
        text=text,
        requested_target=target,
        action=action,
    )


# --- 1. SQLite Task Journal, Transitions & Verification Gate ---

def test_journal_schema_persistence_and_transitions(tmp_path: Path) -> None:
    db = tmp_path / "journal.db"
    j1 = TaskJournal(db)
    assert j1.schema_version() == SCHEMA_VERSION
    t, dup = j1.register_command(_cmd("RAM status", key="k-persist"))
    assert dup is False and t.state == DurableTaskState.RECEIVED

    # Disallowed direct jump RECEIVED -> COMPLETED without evidence
    with pytest.raises(JournalVerificationError):
        j1.transition(t.task_id, DurableTaskState.COMPLETED)

    # Illegal transition RECEIVED -> COMPLETED even with evidence (must go via READY/RUNNING/VERIFYING)
    ev = VerificationEvidence(evidence_type="os_telemetry", verified_by="win_verifier", passed=True, summary="RAM OK")
    with pytest.raises(InvalidStateTransitionError):
        j1.transition(t.task_id, DurableTaskState.COMPLETED, evidence=ev)

    # Self-certifier forbidden
    j1.transition(t.task_id, DurableTaskState.READY)
    j1.transition(t.task_id, DurableTaskState.RUNNING)
    j1.transition(t.task_id, DurableTaskState.VERIFYING)
    with pytest.raises(JournalVerificationError):
        j1.transition(
            t.task_id,
            DurableTaskState.COMPLETED,
            evidence=VerificationEvidence(evidence_type="self", verified_by="hermes", passed=True, summary="done"),
        )

    j1.transition(t.task_id, DurableTaskState.COMPLETED, evidence=ev)

    # Reopen journal -> COMPLETED persisted!
    j2 = TaskJournal(db)
    loaded = j2.get_task(t.task_id)
    assert loaded is not None and loaded.state == DurableTaskState.COMPLETED
    assert len(j2.get_events(t.task_id)) >= 5


def test_restart_recovery_rules(tmp_path: Path) -> None:
    db = tmp_path / "recovery.db"
    j = TaskJournal(db)
    t0 = datetime.now(timezone.utc)

    # Completed stays completed
    t_done, _ = j.register_command(_cmd("done", key="r-done"), is_read_only=True, now=t0)
    j.transition(t_done.task_id, DurableTaskState.READY, now=t0)
    j.transition(t_done.task_id, DurableTaskState.RUNNING, now=t0)
    j.transition(t_done.task_id, DurableTaskState.VERIFYING, now=t0)
    j.transition(
        t_done.task_id,
        DurableTaskState.COMPLETED,
        evidence=VerificationEvidence(evidence_type="ok", verified_by="v1", passed=True, summary="ok"),
        now=t0,
    )

    # Cancelled stays cancelled
    t_cancel, _ = j.register_command(_cmd("cancel", key="r-cancel"), now=t0)
    j.request_cancel(t_cancel.task_id, now=t0)

    # Interrupted read-only resumes to READY
    t_ro, _ = j.register_command(_cmd("ro", key="r-ro"), is_read_only=True, has_side_effect=False, max_attempts=3, now=t0)
    j.transition(t_ro.task_id, DurableTaskState.READY, now=t0)
    j.claim_next_ready("worker-1", now=t0)

    # Interrupted side-effect NEVER auto-repeats -> UNVERIFIED
    t_se, _ = j.register_command(_cmd("se", key="r-se"), is_read_only=False, has_side_effect=True, now=t0)
    j.transition(t_se.task_id, DurableTaskState.READY, now=t0)
    j.claim_next_ready("worker-1", now=t0)

    # Expired approval task -> EXPIRED
    t_exp, _ = j.register_command(_cmd("exp", key="r-exp"), ttl_seconds=10, now=t0)
    j.transition(t_exp.task_id, DurableTaskState.AWAITING_APPROVAL, now=t0)

    report = recover_after_restart(j, now=t0 + timedelta(seconds=60))
    assert t_ro.task_id in report.resumed_read_only
    assert t_se.task_id in report.marked_unverified_side_effects
    assert report.expired_count == 1
    assert j.get_task(t_done.task_id).state == DurableTaskState.COMPLETED
    assert j.get_task(t_cancel.task_id).state == DurableTaskState.CANCELLED
    assert j.get_task(t_ro.task_id).state == DurableTaskState.READY
    assert j.get_task(t_se.task_id).state == DurableTaskState.UNVERIFIED
    assert j.get_task(t_exp.task_id).state == DurableTaskState.EXPIRED


def test_idempotency_across_separate_python_process(tmp_path: Path) -> None:
    db = tmp_path / "cross_proc.db"
    j = TaskJournal(db)
    t1, dup1 = j.register_command(_cmd("RAM kitni use ho rahi hai", key="idem-proc-1"))
    assert dup1 is False

    # Separate Python process opens the same SQLite DB and replays the command
    child_code = f"""
import json, sys
from pathlib import Path
sys.path.insert(0, {str(REPO_ROOT)!r})
from core.contracts import ChannelType, IncomingCommand, TargetDevice, UserIdentity
from core.idempotency import IdempotencyConflictError
from core.task_journal import TaskJournal

j = TaskJournal(Path({str(db)!r}))
same_cmd = IncomingCommand(
    request_id='req-idem-proc-1',
    idempotency_key='idem-proc-1',
    actor=UserIdentity(actor_ref='owner-raj', channel=ChannelType.DESKTOP_HUD, authenticated=True, is_owner=True),
    text='RAM kitni use ho rahi hai',
    requested_target=TargetDevice.AUTO,
    action='device.status',
)
t2, dup2 = j.register_command(same_cmd)
conflict = False
try:
    bad = same_cmd.model_copy(update={{'text': 'DIFFERENT CMD'}})
    j.register_command(bad)
except IdempotencyConflictError:
    conflict = True
print(json.dumps({{'task_id': t2.task_id, 'dup': dup2, 'conflict': conflict}}))
"""
    proc = subprocess.run([sys.executable, "-c", child_code], capture_output=True, text=True, timeout=15)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout.strip())
    assert out["task_id"] == t1.task_id
    assert out["dup"] is True
    assert out["conflict"] is True


def test_concurrent_duplicate_submission_and_atomic_queue_claim(tmp_path: Path) -> None:
    db = tmp_path / "concurrent.db"
    j = TaskJournal(db)
    cmd = _cmd("CPU usage batao", key="idem-concurrent")

    def _submit(_i: int):
        return j.register_command(cmd)

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        results = list(ex.map(_submit, range(10)))

    task_ids = {r[0].task_id for r in results}
    assert len(task_ids) == 1
    tid = next(iter(task_ids))
    assert sum(1 for r in results if not r[1]) == 1  # exactly one original creation

    j.transition(tid, DurableTaskState.READY)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        claims = list(ex.map(lambda i: j.claim_next_ready(f"w-{i}"), range(4)))
    claimed_tasks = [c for c in claims if c is not None]
    assert len(claimed_tasks) == 1  # atomic single claim


# --- 2. Device Registry, Heartbeat, Stale & Response Validation ---

def test_device_registry_heartbeat_stale_and_response_validation(tmp_path: Path) -> None:
    reg = DeviceRegistry(tmp_path / "devices.db", stale_after_sec=45.0)
    t0 = datetime.now(timezone.utc)
    reg.register(
        DeviceRegisterRequest(
            device_id="lap-1",
            device_class=TargetDevice.LAPTOP,
            display_name="RAJ Laptop",
            session_id="sess-A",
            capabilities=["telemetry"],
            supported_actions=["device.status", "app.launch"],
            interactive_desktop=True,
        ),
        now=t0,
    )
    reg.register(
        DeviceRegisterRequest(
            device_id="mob-1",
            device_class=TargetDevice.MOBILE,
            display_name="Owner Mobile",
            session_id="sess-M",
            capabilities=["channel.telegram_client"],
            supported_actions=[],
            interactive_desktop=False,
        ),
        now=t0,
    )

    # Wrong session heartbeat rejected
    ok_bad, code_bad, _ = reg.record_heartbeat(
        HeartbeatRequest(device_id="lap-1", session_id="sess-WRONG"),
        now=t0 + timedelta(seconds=10),
    )
    assert ok_bad is False and code_bad == "SESSION_ID_MISMATCH"

    # Valid heartbeat keeps ONLINE
    ok_good, _, rec = reg.record_heartbeat(
        HeartbeatRequest(
            device_id="lap-1",
            session_id="sess-A",
            interactive_desktop=True,
            telemetry=DeviceTelemetry(cpu_percent=12.5, ram_percent=55.0),
        ),
        now=t0 + timedelta(seconds=15),
    )
    assert ok_good is True and rec.connection_state(now=t0 + timedelta(seconds=20)) == ConnectionState.ONLINE
    assert rec.connection_state(now=t0 + timedelta(seconds=70)) == ConnectionState.STALE

    # Telegram presence does NOT grant mobile OS control
    mob_res = resolve_device_target(
        TargetDevice.MOBILE,
        reg.list_devices(),
        required_action="app.launch",
        now=t0 + timedelta(seconds=20),
    )
    assert mob_res.resolved is False and mob_res.error_code == "MOBILE_CAPABILITY_UNAVAILABLE"

    # Explicit PC never falls back to Laptop
    pc_res = resolve_device_target(
        TargetDevice.PC,
        reg.list_devices(),
        required_action="app.launch",
        now=t0 + timedelta(seconds=20),
    )
    assert pc_res.resolved is False and pc_res.error_code == "TARGET_NOT_REGISTERED"

    # Task response envelope validation
    good_env = TaskResponseEnvelope(task_id="t1", device_id="lap-1", session_id="sess-A", ok=True, received_at=t0)
    assert validate_task_response(good_env, expected_task_id="t1", expected_device_id="lap-1", expected_session_id="sess-A", now=t0)[0] is True
    assert validate_task_response(good_env, expected_task_id="t1", expected_device_id="pc-9", expected_session_id="sess-A", now=t0) == (False, "DEVICE_ID_MISMATCH")
    assert validate_task_response(good_env, expected_task_id="t1", expected_device_id="lap-1", expected_session_id="sess-OLD", now=t0) == (False, "SESSION_ID_MISMATCH")
    assert validate_task_response(good_env, expected_task_id="t1", expected_device_id="lap-1", expected_session_id="sess-A", max_age_sec=5, now=t0 + timedelta(seconds=20)) == (False, "STALE_RESPONSE")


# --- 3. Memory Persistence Across Separate Process & Scope Isolation ---

def test_app_memory_separate_process_persistence_and_redaction(tmp_path: Path) -> None:
    db = tmp_path / "qa_memory.db"
    store = AppMemoryStore(db)
    written = store.write(
        scope="owner-raj",
        key="qa_pref",
        content="Prefer concise Hinglish. Fake key gsk_syntheticMemoryKey1234567890",
    )
    assert "gsk_syntheticMemoryKey1234567890" not in written["content"]
    # Scope isolation
    assert store.get(written["memory_id"], scope="other-user") is None
    assert store.search("Hinglish", scope="other-user") == []
    # Separate process readback
    child = f"""
import json, sys
from pathlib import Path
sys.path.insert(0, {str(REPO_ROOT)!r})
from memory.app_memory import AppMemoryStore
s = AppMemoryStore(Path({str(db)!r}))
hits = s.search('Hinglish', scope='owner-raj', limit=5)
print(json.dumps({{'count': len(hits), 'has_key': 'gsk_syntheticMemoryKey' in (hits[0]['content'] if hits else '')}}))
"""
    proc = subprocess.run([sys.executable, "-c", child], capture_output=True, text=True, timeout=15)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout.strip())
    assert out["count"] == 1 and out["has_key"] is False


# --- 4. Native Windows Telemetry, QA File & Orchestrator Routing ---

def test_deterministic_intent_multilingual_and_unknown() -> None:
    for phrase in ("Calculator kholo", "Open calculator", "Calculator chalao", "कैलकुलेटर खोलो"):
        d = classify_deterministic_intent(phrase)
        assert d is not None and d.intent == "app.launch_calculator"
    assert classify_deterministic_intent("RAM kitni use ho rahi hai").intent == "system.ram_usage"
    assert classify_deterministic_intent("CPU usage batao").intent == "system.cpu_usage"
    assert classify_deterministic_intent("Battery kitni hai").intent == "system.battery_state"
    assert classify_deterministic_intent("Disk space check karo").intent == "system.disk_summary"
    assert classify_deterministic_intent("Kaunse devices online hain").intent == "device.list_online"
    assert classify_deterministic_intent("Mere pending tasks dikhao").intent == "task.list_pending"
    assert classify_deterministic_intent("System status batao").intent == "system.status"
    assert classify_deterministic_intent("cancel task-abcdef123456").intent == "task.cancel"
    assert classify_deterministic_intent("Tell me a random sci-fi poem") is None


def test_native_windows_telemetry_and_qa_file_safety(tmp_path: Path) -> None:
    adapter = NativeWindowsAdapter(device_id="lap-test", qa_dir=tmp_path / "qa")
    cpu = adapter.get_cpu_usage()
    ram = adapter.get_ram_usage()
    disk = adapter.get_disk_summary()
    t = adapter.get_system_time()
    wins = adapter.list_running_windows(limit=10)
    assert 0.0 <= cpu["cpu_percent"] <= 100.0
    assert ram["total_gb"] > 0
    assert len(disk["drives"]) >= 1
    assert "utc_iso" in t
    if wins["ok"]:
        for w in wins["windows"]:
            assert "title" not in w  # Privacy: no raw titles logged!

    # QA file create + read + sha256 verification
    w_out, ev = adapter.write_qa_file("marker.txt", "JARVIS_MARKER_2026 gsk_fakeToken1234567890")
    assert w_out["verified"] is True and ev.passed is True
    r_out = adapter.read_qa_file("marker.txt")
    assert r_out["ok"] is True and r_out["sha256"] == w_out["sha256"]
    assert "gsk_fakeToken1234567890" not in r_out["content_redacted"]

    # Path traversal blocked
    bad_res = adapter.execute("write_qa_file", {"filename": "../escape.txt", "content": "nope"})
    assert bad_res.ok is False


def test_skill_registry_binds_exact_three_skills(tmp_path: Path) -> None:
    adapter = NativeWindowsAdapter(device_id="lap-qa", qa_dir=tmp_path / "qa")
    reg = SkillRegistry(REPO_ROOT, adapter)
    statuses = reg.list_statuses()
    assert len(statuses) == 10
    bound = {s.name for s in statuses if s.handler_registered}
    assert len(bound) == 10
    assert "research-brief" in bound
    by_name = {s.name: s for s in statuses}
    assert by_name["research-brief"].blocked is True  # Honest: no live search backend configured
    qa_out, qa_ev = reg.execute_skill("quality-assurance")
    assert qa_out["ok"] is True and qa_ev is not None and qa_ev.passed is True
    doc_out, doc_ev = reg.execute_skill("system-doctor")
    assert doc_out["ok"] is True and doc_ev.passed is True
    rb_out, rb_ev = reg.execute_skill("research-brief")
    assert rb_out["ok"] is False and rb_out["error"] == "RESEARCH_BACKEND_UNCONFIGURED"
    assert rb_ev is not None and rb_ev.passed is False


# --- 5. FastAPI Core Auth, Validation, Health vs Ready & WebSocket ---

def test_fastapi_core_auth_validation_offline_and_ws(tmp_path: Path) -> None:
    token = "synthetic-test-token-12345"
    app = create_app(
        repo_root=REPO_ROOT,
        data_dir=tmp_path / "core_data",
        auth_token=token,
        register_local_device=True,
    )
    headers = {"Authorization": f"Bearer {token}"}

    with TestClient(app) as client:
        # Liveness vs Readiness
        h = client.get("/health")
        assert h.status_code == 200 and h.json()["ok"] is True
        r = client.get("/ready")
        assert r.status_code == 200 and r.json()["ready"] is True

        # Missing auth -> 401 BEFORE 422 body validation!
        no_auth = client.post("/api/commands", json={"text": "   "})
        assert no_auth.status_code == 401

        # Authenticated whitespace-only command -> 422
        empty_cmd = client.post("/api/commands", json={"text": "   "}, headers=headers)
        assert empty_cmd.status_code == 422

        # Authenticated RAM query succeeds & persists
        ram_res = client.post(
            "/api/commands",
            json={"text": "RAM kitni use ho rahi hai", "idempotency_key": "api-ram-1"},
            headers=headers,
        )
        assert ram_res.status_code == 200
        body = ram_res.json()
        assert body["ok"] is True and body["task"]["state"] == "completed"
        tid = body["task"]["task_id"]

        # Duplicate replay returns same task
        dup_res = client.post(
            "/api/commands",
            json={"text": "RAM kitni use ho rahi hai", "idempotency_key": "api-ram-1"},
            headers=headers,
        )
        assert dup_res.status_code == 200 and dup_res.json()["duplicate"] is True
        assert dup_res.json()["task"]["task_id"] == tid

        # Conflict on mutated payload with same key -> 409
        conf_res = client.post(
            "/api/commands",
            json={"text": "CPU usage batao", "idempotency_key": "api-ram-1"},
            headers=headers,
        )
        assert conf_res.status_code == 409

        # Offline PC command never falls back to Laptop
        off_res = client.post(
            "/api/commands",
            json={"text": "RAJ PC par Calculator kholo", "target": "PC", "idempotency_key": "api-pc-off"},
            headers=headers,
        )
        assert off_res.status_code == 200
        assert off_res.json()["ok"] is False
        assert off_res.json()["task"]["error_code"] == "TARGET_NOT_REGISTERED"

        # Events & skills endpoints
        ev_res = client.get(f"/api/tasks/{tid}/events", headers=headers)
        assert ev_res.status_code == 200 and ev_res.json()["count"] >= 4
        sk_res = client.get("/api/skills", headers=headers)
        assert sk_res.status_code == 200 and sk_res.json()["handler_registered_count"] == 10

        # WebSocket auth check
        with client.websocket_connect("/ws/tasks", headers=headers) as ws:
            hello = ws.receive_json()
            assert hello["type"] == "connected"
            ws.send_text("ping")
            assert ws.receive_json()["type"] == "pong"


def test_fastapi_fail_closed_when_server_token_missing(tmp_path: Path) -> None:
    app = create_app(repo_root=REPO_ROOT, data_dir=tmp_path / "no_tok", auth_token="")
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 503
        assert client.get("/api/devices").status_code == 503
