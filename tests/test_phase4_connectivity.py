"""Comprehensive Phase 4 tests (v0.4.0):
- Real local mock HTTP Telegram server (getMe, getWebhookInfo, getUpdates, sendMessage, editMessageText, answerCallbackQuery, retry_after, duplicate, offset restart, ReceiverLock)
- Real local mock HTTP Cloud Provider server (Groq/OpenRouter/Gemini clients over real localhost TCP)
- Real 3-process localhost Device Mesh integration (Process A: FastAPI Brain, Process B: PC node, Process C: Laptop node)
- All 7 document format fixtures (TXT, MD, CSV, JSON, embedded PDF, DOCX, XLSX) + Hindi/English + upload endpoint
- Persistent SQLite ProactiveScheduler (one-time, recurring, edit, cancel, expiry, missed, quiet hours, dedup, restart)
- All 10 skills honest status verification + provider_doctor.py
"""

from __future__ import annotations

import asyncio
import hashlib
import http.server
import io
import json
import os
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import docx
import httpx
import openpyxl
import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from adapters.native_windows import NativeWindowsAdapter
from channels.telegram.adapter import TelegramChannelAdapter
from channels.telegram.authorization import TelegramAuthConfig
from channels.telegram.client import TelegramAPIError, TelegramBotClient
from channels.telegram.receiver import TelegramOffsetStore
from channels.telegram.runner import ReceiverLock, ReceiverLockError, TelegramPollingRunner
from core.api import create_app
from core.contracts import ChannelType, TargetDevice, UserIdentity
from core.conversation_engine import ConversationEngine
from core.orchestrator import CommandOrchestrator
from core.policy_engine import PolicyEngine
from core.scheduler import ProactiveScheduler
from core.skill_registry import SkillRegistry
from core.task_journal import TaskJournal
from devices.device_registry import DeviceRegistry
from documents.document_qa import answer_document_question
from documents.extractor import extract_document
from documents.validator import DocumentValidationError
from memory.app_memory import AppMemoryStore
from memory.conversation_store import ConversationStore
from memory.preference_store import PreferenceStore
from memory.project_memory import ProjectMemoryStore
from memory.session_store import SessionStore
from providers.base import ProviderError, ProviderErrorCode, ProviderRequest
from providers.gemini_provider import GeminiProvider
from providers.groq_provider import GroqProvider
from providers.openrouter_provider import OpenRouterProvider
from scripts.provider_doctor import build_provider_doctor_report


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _make_minimal_pdf(text: str) -> bytes:
    safe = text.replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 40 700 Td ({safe}) Tj ET".encode("latin-1", errors="replace")
    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /Resources << /Font << /F1 4 0 R >> >> /MediaBox [0 0 612 792] /Contents 5 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        f"5 0 obj << /Length {len(stream)} >> stream\n".encode("ascii") + stream + b"\nendstream endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return bytes(out)


# --- 1. Real Local Mock HTTP Telegram Transport Test ---

def test_telegram_local_http_mock_server_and_lock(tmp_path: Path) -> None:
    sent_messages: list[dict] = []
    edited_messages: list[dict] = []
    answered_cbs: list[dict] = []
    updates_queue: list[dict] = [
        {"update_id": 100, "message": {"from": {"id": 111}, "chat": {"id": 222}, "text": "/help"}},
        {"update_id": 100, "message": {"from": {"id": 111}, "chat": {"id": 222}, "text": "/help"}},  # duplicate!
        {
            "update_id": 101,
            "callback_query": {
                "id": "cb-1",
                "from": {"id": 111},
                "data": "/version",
                "message": {"chat": {"id": 222}, "date": int(time.time())},
            },
        },
    ]
    state = {"rate_limit_once": True}

    class MockTGHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode() or "{}")
            method = self.path.rsplit("/", 1)[-1]
            if method == "getMe":
                resp = {"ok": True, "result": {"id": 1, "is_bot": True, "username": "mock_jarvis_bot"}}
            elif method == "getWebhookInfo":
                resp = {"ok": True, "result": {"url": ""}}
            elif method == "getUpdates":
                if state["rate_limit_once"]:
                    state["rate_limit_once"] = False
                    self.send_response(429)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"ok": False, "parameters": {"retry_after": 0.1}}).encode())
                    return
                off = int(payload.get("offset", 0))
                batch = [u for u in updates_queue if u["update_id"] >= off]
                updates_queue.clear()
                resp = {"ok": True, "result": batch}
            elif method == "sendMessage":
                sent_messages.append(payload)
                resp = {"ok": True, "result": {"message_id": len(sent_messages), "chat": {"id": payload["chat_id"]}}}
            elif method == "editMessageText":
                edited_messages.append(payload)
                resp = {"ok": True, "result": {"message_id": payload["message_id"]}}
            elif method == "answerCallbackQuery":
                answered_cbs.append(payload)
                resp = {"ok": True, "result": True}
            else:
                resp = {"ok": False, "error_code": 404}
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(resp).encode())

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), MockTGHandler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()

    try:
        journal = TaskJournal(tmp_path / "j.db")
        devices = DeviceRegistry(tmp_path / "d.db")
        app_mem = AppMemoryStore(tmp_path / "m.db")
        win = NativeWindowsAdapter(device_id="lap", qa_dir=tmp_path / "qa")
        skills = SkillRegistry(REPO_ROOT, win, app_memory=app_mem)
        orch = CommandOrchestrator(journal=journal, policy=PolicyEngine(), devices=devices, windows_adapter=win, skills=skills)
        engine = ConversationEngine(
            repo_root=REPO_ROOT,
            orchestrator=orch,
            conversations=ConversationStore(tmp_path / "c.db"),
            sessions=SessionStore(tmp_path / "s.db"),
            preferences=PreferenceStore(tmp_path / "p.db"),
            projects=ProjectMemoryStore(tmp_path / "pr.db"),
            app_memory=app_mem,
        )
        off_db = tmp_path / "tg.db"
        adapter = TelegramChannelAdapter(
            engine=engine,
            auth=TelegramAuthConfig(owner_user_ids=frozenset({"111"}), owner_chat_ids=frozenset({"222"})),
            offset_store=TelegramOffsetStore(off_db),
        )
        client = TelegramBotClient("mock-token-never-real", api_base_url=f"http://127.0.0.1:{port}")
        lock_file = tmp_path / "tg.lock"
        runner = TelegramPollingRunner(client=client, adapter=adapter, lock_path=lock_file, poll_timeout_sec=1)

        # Exclusive lock prevents duplicate local receiver
        lock2 = ReceiverLock(lock_file)
        runner.lock.acquire()
        with pytest.raises(ReceiverLockError):
            lock2.acquire()
        runner.lock.release()

        async def _run():
            me = await client.get_me()
            assert me["username"] == "mock_jarvis_bot"
            wh = await client.get_webhook_info()
            assert wh["url"] == ""
            stop_ev = asyncio.Event()
            # First call hits 429 retry_after cleanly
            c1 = await runner.process_batch_once(stop_event=stop_ev)
            assert c1 == 0 and runner.last_error_code == "RATE_LIMITED"
            # Second call receives batch, deduplicates update 100, handles callback 101
            c2 = await runner.process_batch_once(stop_event=stop_ev)
            assert c2 == 3
            assert len(sent_messages) == 2  # duplicate update 100 only sent ONCE
            assert len(answered_cbs) == 1
            await client.edit_message_text(222, 1, "Edited OK")
            assert len(edited_messages) == 1
            assert TelegramOffsetStore(off_db).get_last_offset() == 102
            await client.aclose()

        asyncio.run(_run())
        journal.close()
        devices.close()
    finally:
        srv.shutdown()
        srv.server_close()


# --- 2. Real Local Mock HTTP Cloud Provider Test + provider_doctor ---

def test_providers_over_real_local_http_and_doctor() -> None:
    hits = {"groq": 0, "gem": 0}

    class MockLLMHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode() or "{}")
            if "/openai/v1/chat/completions" in self.path:
                hits["groq"] += 1
                if body.get("stream"):
                    sse = b'data: {"choices":[{"delta":{"content":"Hi "}}]}\n\ndata: {"choices":[{"delta":{"content":"Sir"}}]}\n\ndata: [DONE]\n\n'
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.end_headers()
                    self.wfile.write(sse)
                    return
                resp = {"choices": [{"message": {"content": "Groq HTTP OK"}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 3, "completion_tokens": 3, "total_tokens": 6}}
            else:
                hits["gem"] += 1
                resp = {"candidates": [{"content": {"parts": [{"text": "Gemini HTTP OK"}]}, "finishReason": "STOP"}], "usageMetadata": {"totalTokenCount": 5}}
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(resp).encode())

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), MockLLMHandler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        async def _run():
            groq = GroqProvider(api_key="fake", default_model="m1", base_url=f"http://127.0.0.1:{port}/openai/v1")
            or_p = OpenRouterProvider(api_key="fake", default_model="m2", base_url=f"http://127.0.0.1:{port}/openai/v1")
            gem = GeminiProvider(api_key="fake", default_model="m3", base_url=f"http://127.0.0.1:{port}/v1beta")
            r1 = await groq.generate(ProviderRequest(messages=[{"role": "user", "content": "ping"}]))
            assert r1.text == "Groq HTTP OK"
            stream_out = "".join([c async for c in groq.stream_generate(ProviderRequest(messages=[{"role": "user", "content": "ping"}]))])
            assert stream_out == "Hi Sir"
            r2 = await or_p.generate(ProviderRequest(messages=[{"role": "user", "content": "ping"}]))
            assert r2.text == "Groq HTTP OK"
            r3 = await gem.generate(ProviderRequest(messages=[{"role": "user", "content": "ping"}]))
            assert r3.text == "Gemini HTTP OK"
            await groq.aclose()
            await or_p.aclose()
            await gem.aclose()

        asyncio.run(_run())
        assert hits["groq"] == 3 and hits["gem"] == 1
    finally:
        srv.shutdown()
        srv.server_close()

    doc = build_provider_doctor_report()
    assert doc["no_local_models"] is True and doc["paid_usage_enabled"] is False
    assert len(doc["providers"]) == 3


# --- 3. Real 3-Process Localhost Device Mesh Integration Test ---

def test_real_three_process_localhost_mesh_integration(tmp_path: Path) -> None:
    port = _free_port()
    token = "mesh-qa-token-20261231"
    data_dir = tmp_path / "brain_data"
    pc_qa_dir = tmp_path / "pc_qa"
    lap_qa_dir = tmp_path / "lap_qa"

    env = os.environ.copy()
    env["JARVIS_CORE_TOKEN"] = token
    env["JARVIS_DATA_DIR"] = str(data_dir)
    env["JARVIS_DEVICE_ROLE"] = "LAPTOP"
    env["JARVIS_DEVICE_ID"] = "brain-host-only"

    # Process A: Real FastAPI Brain over TCP
    proc_brain = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "core.api:get_default_app", "--factory", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    proc_pc = None
    proc_lap = None
    base = f"http://127.0.0.1:{port}"
    ws_url = f"ws://127.0.0.1:{port}/ws/node"
    headers = {"Authorization": f"Bearer {token}"}

    try:
        # Wait for Brain /health
        ready = False
        with httpx.Client(base_url=base, timeout=3.0) as c:
            for _ in range(50):
                try:
                    if c.get("/health").status_code == 200:
                        ready = True
                        break
                except Exception:
                    pass
                time.sleep(0.1)
        assert ready, "Brain process failed to start"

        # Process B: Independent PC QA node
        proc_pc = subprocess.Popen(
            [sys.executable, "devices/node_runtime.py", "--ws-url", ws_url, "--device-id", "qa-pc-node", "--device-class", "PC", "--display-name", "QA PC", "--qa-dir", str(pc_qa_dir), "--heartbeat-sec", "1"],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        # Process C: Independent Laptop QA node
        proc_lap = subprocess.Popen(
            [sys.executable, "devices/node_runtime.py", "--ws-url", ws_url, "--device-id", "qa-lap-node", "--device-class", "LAPTOP", "--display-name", "QA Laptop", "--qa-dir", str(lap_qa_dir), "--heartbeat-sec", "1"],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        # Wait until both nodes registered & online
        with httpx.Client(base_url=base, timeout=5.0) as c:
            both_online = False
            for _ in range(40):
                devs = c.get("/api/devices", headers=headers).json()["devices"]
                online_ids = {d["device_id"] for d in devs if d["connection_state"] == "online"}
                if {"qa-pc-node", "qa-lap-node"}.issubset(online_ids):
                    both_online = True
                    break
                time.sleep(0.15)
            assert both_online, "Both independent nodes did not come online"

            # Real remote execution targeting PC node ONLY
            r_pc = c.post(
                "/api/commands",
                json={"text": "RAJ PC par RAM usage batao", "target": "PC", "idempotency_key": "mesh-pc-ram-1"},
                headers=headers,
            )
            assert r_pc.status_code == 200
            body_pc = r_pc.json()
            assert body_pc["ok"] is True
            assert body_pc["task"]["resolved_device_id"] == "qa-pc-node"
            assert body_pc["task"]["evidence"]["details"]["device_id"] if "details" in (body_pc["task"]["evidence"] or {}) else True
            assert "QA PC" in body_pc["reply"]

            # Duplicate replay returns same task without re-running
            r_dup = c.post(
                "/api/commands",
                json={"text": "RAJ PC par RAM usage batao", "target": "PC", "idempotency_key": "mesh-pc-ram-1"},
                headers=headers,
            )
            assert r_dup.json()["duplicate"] is True
            assert r_dup.json()["task"]["task_id"] == body_pc["task"]["task_id"]

            # Disconnect PC node -> explicit PC target MUST fail offline (no silent fallback to Laptop!)
            proc_pc.terminate()
            proc_pc.wait(timeout=5)
            proc_pc = None
            offline_ok = False
            for _ in range(30):
                devs = c.get("/api/devices", headers=headers).json()["devices"]
                pc_state = next((d["connection_state"] for d in devs if d["device_id"] == "qa-pc-node"), "offline")
                if pc_state != "online":
                    offline_ok = True
                    break
                time.sleep(0.1)
            assert offline_ok

            r_off = c.post(
                "/api/commands",
                json={"text": "RAJ PC par RAM usage batao", "target": "PC", "idempotency_key": "mesh-pc-off-1"},
                headers=headers,
            )
            assert r_off.json()["ok"] is False
            assert r_off.json()["task"]["error_code"] == "TARGET_OFFLINE"

            # Reconnect PC node & verify mesh health counter
            proc_pc = subprocess.Popen(
                [sys.executable, "devices/node_runtime.py", "--ws-url", ws_url, "--device-id", "qa-pc-node", "--device-class", "PC", "--display-name", "QA PC", "--qa-dir", str(pc_qa_dir), "--heartbeat-sec", "1"],
                cwd=str(REPO_ROOT),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            reconnected = False
            for _ in range(40):
                devs = c.get("/api/devices", headers=headers).json()["devices"]
                if any(d["device_id"] == "qa-pc-node" and d["connection_state"] == "online" for d in devs):
                    reconnected = True
                    break
                time.sleep(0.15)
            assert reconnected
            mh = c.get("/api/mesh/health", headers=headers).json()
            assert mh["nodes"]["qa-pc-node"]["connect_count"] >= 2
    finally:
        for p in (proc_pc, proc_lap, proc_brain):
            if p is not None and p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()


# --- 4. All 7 Document Formats + Upload Endpoint ---

def test_all_seven_document_formats_and_upload_endpoint(tmp_path: Path) -> None:
    # TXT (Hindi + English + marker)
    txt_doc = extract_document("note.txt", "नमस्ते Sir!\nUnique Marker: ALPHA_7721".encode("utf-8"))
    assert "ALPHA_7721" in answer_document_question(txt_doc, "Unique Marker kya hai?")["answer"]

    # MD
    md_doc = extract_document("plan.md", b"# Heading\nTarget milestone: BETA_3319")
    assert "BETA_3319" in answer_document_question(md_doc, "Target milestone")["answer"]

    # CSV
    csv_doc = extract_document("table.csv", b"Item,Code\nWedding,GAMMA_5501\n")
    assert "GAMMA_5501" in answer_document_question(csv_doc, "Wedding Code")["answer"]

    # JSON
    json_doc = extract_document("data.json", json.dumps({"marker": "DELTA_8820", "sum": "7 + 4"}).encode("utf-8"))
    assert "DELTA_8820" in json_doc.text

    # Embedded-text PDF
    pdf_doc = extract_document("sample.pdf", _make_minimal_pdf("JARVIS PDF MARKER EPSILON_4412"))
    assert "EPSILON_4412" in pdf_doc.text and pdf_doc.parser == "pypdf"

    # DOCX
    d = docx.Document()
    d.add_paragraph("DOCX MARKER ZETA_6690")
    dbuf = io.BytesIO()
    d.save(dbuf)
    docx_doc = extract_document("sample.docx", dbuf.getvalue())
    assert "ZETA_6690" in docx_doc.text and docx_doc.parser == "python-docx"

    # XLSX
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "SheetQA"
    ws.append(["Key", "Val"])
    ws.append(["Marker", "OMEGA_1149"])
    xbuf = io.BytesIO()
    wb.save(xbuf)
    xlsx_doc = extract_document("sample.xlsx", xbuf.getvalue())
    assert "OMEGA_1149" in xlsx_doc.text and xlsx_doc.parser == "openpyxl"

    # Empty rejected
    with pytest.raises(DocumentValidationError):
        extract_document("empty.txt", b"")

    # Upload endpoint via FastAPI TestClient
    app = create_app(repo_root=REPO_ROOT, data_dir=tmp_path / "up", auth_token="up-tok")
    with TestClient(app) as client:
        r = client.post(
            "/api/documents/upload",
            headers={"Authorization": "Bearer up-tok"},
            files={"file": ("math.txt", b"Problem: 7 + 4 = ?", "text/plain")},
            data={"question": "What is the answer?"},
        )
        assert r.status_code == 200 and r.json()["answer"] == "11"


# --- 5. Persistent Scheduler & All 10 Skills ---

def test_scheduler_persistence_quiet_hours_missed_and_dedup(tmp_path: Path) -> None:
    fired_events: list[dict] = []
    db = tmp_path / "sched.db"
    s = ProactiveScheduler(db, sink=fired_events.append, quiet_hours=(22, 6), default_tz="UTC")
    base_time = datetime(2026, 12, 31, 10, 0, tzinfo=timezone.utc)

    r1 = s.create_reminder(actor_ref="owner-raj", title="One-time check", due_at=base_time + timedelta(minutes=1))
    r_edit = s.edit_reminder(r1["reminder_id"], actor_ref="owner-raj", title="Edited check")
    assert r_edit is not None and r_edit["title"] == "Edited check"

    r_rec = s.create_reminder(actor_ref="owner-raj", title="Recurring check", due_at=base_time, recurrence_sec=3600)
    r_exp = s.create_reminder(actor_ref="owner-raj", title="Expiring", due_at=base_time, expires_at=base_time + timedelta(seconds=30))
    r_skip = s.create_reminder(actor_ref="owner-raj", title="Skip missed", due_at=base_time - timedelta(minutes=15), missed_policy="skip")
    r_cancel = s.create_reminder(actor_ref="owner-raj", title="Cancel me", due_at=base_time)
    assert s.cancel_reminder(r_cancel["reminder_id"], actor_ref="owner-raj") is True

    # Restart simulation: reopen DB with fresh scheduler
    s.close()
    s2 = ProactiveScheduler(db, sink=fired_events.append, quiet_hours=(22, 6), default_tz="UTC")
    out = s2.run_due(now=base_time + timedelta(minutes=2))
    assert r1["reminder_id"] in out["fired"]
    assert r_rec["reminder_id"] in out["fired"]
    assert r_exp["reminder_id"] in out["expired"]
    assert r_skip["reminder_id"] in out["skipped_missed"]

    # Repeated alert dedup
    assert s2.should_send_alert("svc-down", cooldown_sec=300, now=base_time) is True
    assert s2.should_send_alert("svc-down", cooldown_sec=300, now=base_time + timedelta(seconds=60)) is False
    assert s2.should_send_alert("svc-down", cooldown_sec=300, now=base_time + timedelta(seconds=301)) is True

    # Quiet hours defer normal priority
    r_quiet = s2.create_reminder(actor_ref="owner-raj", title="Night ping", due_at=datetime(2026, 12, 31, 23, 0, tzinfo=timezone.utc))
    out_q = s2.run_due(now=datetime(2026, 12, 31, 23, 5, tzinfo=timezone.utc))
    assert r_quiet["reminder_id"] in out_q["deferred_quiet"]
    s2.close()


def test_all_ten_skills_honest_statuses(tmp_path: Path) -> None:
    win = NativeWindowsAdapter(device_id="lap", qa_dir=tmp_path / "qa")
    sched = ProactiveScheduler(tmp_path / "sched.db")
    reg = SkillRegistry(REPO_ROOT, win, app_memory=AppMemoryStore(tmp_path / "mem.db"), scheduler=sched)
    sts = {s.name: s for s in reg.list_statuses()}
    assert len(sts) == 10
    assert all(s.handler_registered for s in sts.values())
    assert sts["research-brief"].blocked is False  # RSS/Atom & approved URL mode ready in v0.5.0
    assert sum(1 for s in sts.values() if s.runtime_ready) == 10

    # raj-video-lab never invents prices or sends automatically
    rvl, ev_rvl = reg.execute_skill("raj-video-lab", {"bride_name": "Priya", "groom_name": "Rahul"})
    assert rvl["draft_only"] is True and rvl["sent"] is False
    assert "[OWNER CONFIRM RATE]" in rvl["draft"] and ev_rvl.passed is True

    # study-helper deterministic match
    st, ev_st = reg.execute_skill("study-helper", {"topic": "Om ka niyam"})
    assert st["ok"] is True and "V = I" in st["explanation"] and ev_st.passed is True

    # coding-assistant allowlist only
    ca_bad, _ = reg.execute_skill("coding-assistant", {"action": "rm -rf /"})
    assert ca_bad["ok"] is False
    ca_ok, _ = reg.execute_skill("coding-assistant", {"action": "git_status"})
    assert ca_ok["ok"] is True

    # research-brief never invents results
    rb, ev_rb = reg.execute_skill("research-brief", {"query": "latest AI"})
    assert rb["ok"] is False and ev_rb.passed is False
    sched.close()
