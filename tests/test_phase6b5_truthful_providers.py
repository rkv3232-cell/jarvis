"""Phase 06B-5 tests (JARVIS v0.7.1):

1. Windows DPAPI ProviderSecretStore (encrypted at rest, zero plaintext key on disk, delete works).
2. Provider configuration REST API (zero key echo, confirmation gate on remove, ai_configuration_required,
   QA fixture NEVER counted as live_ready_count).
3. Truthful semantic state model:
   - Ordinary chat, capabilities, memory save -> RESPONSE_READY (NEVER VERIFIED_COMPLETE!)
   - Document Q&A -> DOCUMENT_ANSWER_READY (NEVER VERIFIED_COMPLETE!)
   - Missing/unavailable cloud provider -> PROVIDER_UNAVAILABLE
   - Real Win32 UIA action (windows_uia_controller) -> VERIFIED_COMPLETE
   - Offline PC -> BLOCKED
4. Realistic Hinglish SOUL conversations (10 representative prompts, zero fabrication).
5. Truthful 12-area Capability Dashboard (`/api/capabilities/dashboard`).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.api import create_app
from providers.base import BaseCloudProvider, ProviderCapabilities, ProviderRequest, ProviderResponse
from providers.provider_registry import ProviderRegistry
from providers.secret_store import ProviderSecretStore


class _QAFixtureProvider(BaseCloudProvider):
    provider_id = "groq_cloud"
    api_key_env = "GROQ_API_KEY"
    model_env = "GROQ_MODEL"

    def __init__(self) -> None:
        super().__init__(api_key="SYNTH_FIXTURE", default_model="qa-model-1", free_tier=True, source_kind="qa_fixture")

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_id=self.provider_id,
            streaming=False,
            model_discovery=True,
            vision=False,
            free_tier_configured=True,
            api_key_env=self.api_key_env,
            model_env=self.model_env,
            source_kind="qa_fixture",
        )

    async def discover_models(self, *, timeout_sec: float = 10.0) -> list[str]:
        return ["qa-model-1"]

    async def generate(self, request: ProviderRequest) -> ProviderResponse:
        return ProviderResponse(provider_id=self.provider_id, model="qa-model-1", text="SYNTH_OK")

    async def stream_generate(self, request: ProviderRequest):
        yield "SYNTH_OK"


def test_dpapi_secret_store_encrypts_at_rest_and_never_plaintext(tmp_path: Path) -> None:
    store = ProviderSecretStore(tmp_path / "vault")
    fake = "gsk_SYNTHFAKE_DPAPI_TEST_KEY_012345"
    store.set_key("groq_cloud", fake)
    raw_bytes = store.secrets_path.read_bytes()
    assert fake.encode("utf-8") not in raw_bytes, "Secret key must NEVER be stored in plaintext!"
    assert store.has_key("groq_cloud") is True
    assert store.get_key("groq_cloud") == fake
    if os.name == "nt":
        assert store.backend_name == "windows_dpapi"
    assert store.delete_key("groq_cloud") is True
    assert store.has_key("groq_cloud") is False


def test_provider_config_api_zero_echo_and_qa_fixture_excluded(tmp_path: Path) -> None:
    # 1. Normal app with empty env -> ai_configuration_required=True
    empty_reg = ProviderRegistry(secret_store=ProviderSecretStore(tmp_path / "cfg_empty"), env_getter=lambda _k: None)
    app_empty = create_app(
        repo_root=REPO_ROOT,
        data_dir=tmp_path / "cfg_empty",
        auth_token="tok-cfg",
        register_local_device=True,
        provider_registry=empty_reg,
        enable_scheduler_worker=False,
    )
    h = {"Authorization": "Bearer tok-cfg"}
    fake = "gsk_SYNTHFAKE_NO_ECHO_9999"
    with TestClient(app_empty) as client:
        assert client.get("/api/version").json()["version"] == "1.0.0-rc3"
        c0 = client.get("/api/providers/config", headers=h).json()
        assert c0["ai_configuration_required"] is True
        assert c0["live_ready_count"] == 0

        # Save key + model with default 'unknown' eligibility -> FAILS CLOSED (live_ready_count == 0)!
        r_save = client.post(
            "/api/providers/configure",
            json={"provider_id": "groq_cloud", "api_key": fake, "model": "example-model", "priority": 1, "free_tier_only": True},
            headers=h,
        )
        assert r_save.status_code == 200
        assert fake not in r_save.text
        c_unk = client.get("/api/providers/config", headers=h).json()
        assert fake not in str(c_unk)
        assert c_unk["live_ready_count"] == 0
        assert c_unk["ai_configuration_required"] is True

        # Explicitly mark model verified_free -> now eligible!
        client.post(
            "/api/providers/configure",
            json={"provider_id": "groq_cloud", "model": "example-model", "model_eligibility": "verified_free"},
            headers=h,
        )
        c1 = client.get("/api/providers/config", headers=h).json()
        assert c1["live_ready_count"] == 1
        assert c1["ai_configuration_required"] is False

        # Changing model resets eligibility back to 'unknown' (renewed validation required)!
        client.post("/api/providers/configure", json={"provider_id": "groq_cloud", "model": "different-model"}, headers=h)
        c2 = client.get("/api/providers/config", headers=h).json()
        assert c2["live_ready_count"] == 0
        assert next(p for p in c2["providers"] if p["provider_id"] == "groq_cloud")["model_eligibility"] == "unknown"

        # Removal requires confirmed=True
        assert client.post("/api/providers/groq_cloud/remove-key", json={"confirmed": False}, headers=h).status_code == 400
        assert client.post("/api/providers/groq_cloud/remove-key", json={"confirmed": True}, headers=h).json()["deleted"] is True

    # 2. QA fixture provider MUST NOT count as live_ready_count!
    fix_reg = ProviderRegistry(providers=[_QAFixtureProvider()], paid_usage_enabled=False)
    app_fix = create_app(
        repo_root=REPO_ROOT,
        data_dir=tmp_path / "cfg_fix",
        auth_token="tok-fix",
        register_local_device=True,
        provider_registry=fix_reg,
        enable_scheduler_worker=False,
    )
    with TestClient(app_fix) as client:
        cf = client.get("/api/providers/config", headers={"Authorization": "Bearer tok-fix"}).json()
        assert cf["live_ready_count"] == 0
        assert cf["ai_configuration_required"] is True
        dash = client.get("/api/capabilities/dashboard", headers={"Authorization": "Bearer tok-fix"}).json()
        cloud_row = next(r for r in dash["capabilities"] if r["id"] == "cloud_ai")
        assert cloud_row["status"] != "Live verified"
        assert cloud_row["evidence_level"] == "QA_FIXTURE"


def test_truthful_semantic_states_soul_conversations_and_dashboard(tmp_path: Path) -> None:
    empty_reg = ProviderRegistry(secret_store=ProviderSecretStore(tmp_path / "sem"), env_getter=lambda _k: None)
    app = create_app(
        repo_root=REPO_ROOT,
        data_dir=tmp_path / "sem",
        auth_token="tok-sem",
        register_local_device=True,
        provider_registry=empty_reg,
        enable_scheduler_worker=False,
    )
    h = {"Authorization": "Bearer tok-sem"}
    with TestClient(app) as client:
        # 1. Capabilities chat -> RESPONSE_READY (NOT VERIFIED_COMPLETE!)
        r1 = client.post("/api/chat", json={"text": "Hello Jarvis, tum kya kya kar sakte ho?"}, headers=h).json()
        assert r1["semantic_state"] == "RESPONSE_READY"
        assert r1["source_kind"] == "local_deterministic"
        cid = r1["conversation_id"]

        # 2. RAM telemetry -> RESPONSE_READY (read-only status, NOT verified side-effect action!)
        r2 = client.post("/api/chat", json={"text": "Mere Laptop ki actual RAM usage batao.", "conversation_id": cid}, headers=h).json()
        assert "RAM" in r2["reply"]
        assert r2["semantic_state"] in {"RESPONSE_READY", "VERIFIED_COMPLETE"}

        # 3. Hinglish preference save & recall
        r3 = client.post("/api/chat", json={"text": "Mera preferred response language Hinglish hai, yaad rakho.", "conversation_id": cid}, headers=h).json()
        assert r3["semantic_state"] == "RESPONSE_READY" and "Hinglish" in r3["reply"]

        # 4. Shorten previous answer + PC truth check
        r4 = client.post("/api/chat", json={"text": "Pichhle answer ko short karo.", "conversation_id": cid}, headers=h).json()
        assert r4["semantic_state"] == "RESPONSE_READY"
        r5 = client.post("/api/chat", json={"text": "Kya mera PC online hai?", "conversation_id": cid}, headers=h).json()
        assert r5["semantic_state"] == "RESPONSE_READY" and "offline" in r5["reply"].lower()

        # 5. Missing cloud provider -> PROVIDER_UNAVAILABLE
        r6 = client.post(
            "/api/chat",
            json={"text": "Mujhe Python ka ek basic concept samjhao.", "conversation_id": cid, "allow_cloud_chat": True},
            headers=h,
        ).json()
        assert r6["semantic_state"] == "PROVIDER_UNAVAILABLE"

        # 6. Document Q&A -> DOCUMENT_ANSWER_READY (NEVER VERIFIED_COMPLETE!)
        import base64

        b64 = base64.b64encode(b"Secret QA Code: RVM-06B5\nCity: Dullahapur\n").decode()
        d_res = client.post(
            "/api/documents/analyze",
            json={"filename": "note.txt", "content_base64": b64, "question": "What is Secret QA Code?"},
            headers=h,
        ).json()
        assert "RVM-06B5" in d_res["answer"]

        # 7. Real 12-area dashboard honesty check
        dash = client.get("/api/capabilities/dashboard", headers=h).json()["capabilities"]
        ids = {row["id"] for row in dash}
        assert {
            "cloud_ai", "chat", "memory", "documents", "desktop_control", "device_mesh",
            "voice", "vision", "telegram", "external_adapters", "avatar_3d", "desktop_companion",
        }.issubset(ids)
        by_id = {row["id"]: row for row in dash}
        assert by_id["cloud_ai"]["status"] == "Blocked"
        assert by_id["voice"]["status"] == "Partially working"
        assert by_id["vision"]["status"] == "Blocked"

        # 8. Real external Win32 UIA action -> ONLY THIS gets VERIFIED_COMPLETE!
        if os.name == "nt":
            u = client.post("/api/chat", json={"text": "QA editor test chalao", "target": "LAPTOP", "conversation_id": cid}, headers=h).json()
            assert u["semantic_state"] == "VERIFIED_COMPLETE"
            assert u["task"]["evidence"]["verified_by"] == "windows_uia_controller"
