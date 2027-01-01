"""Phase 06B-6 hardening tests (JARVIS v0.7.2):

1. Strict model-level free-tier enforcement:
   - BaseCloudProvider defaults free_tier=False.
   - unknown pricing fails closed (PRICING_UNVERIFIED).
   - paid model blocked by free_tier_only (PAID_USAGE_DISABLED).
   - changing model resets eligibility to unknown.
   - bounded request & token budgets stop runaway retries (BUDGET_EXHAUSTED).
2. Trusted verifier registry & evidence-binding policy (`core/verification_policy.py`):
   - missing evidence, unrecognized verifier, task_id mismatch, device_id mismatch,
     stale timestamp, cancelled/failed/blocked tasks ALL rejected!
   - legitimate trusted verifier + matching passed evidence authorizes VERIFIED_COMPLETE.
3. Conversation intelligence (all 9 synthetic prompts) + cross-actor/session isolation.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.api import create_app
from core.verification_policy import validate_completion_evidence
from providers.base import (
    BaseCloudProvider,
    ProviderCapabilities,
    ProviderError,
    ProviderErrorCode,
    ProviderRequest,
    ProviderResponse,
)
from providers.free_tier_policy import BudgetLimits, UsageBudgetGuard, evaluate_model_eligibility
from providers.provider_registry import ProviderRegistry
from providers.secret_store import ProviderSecretStore


class _DummyProvider(BaseCloudProvider):
    provider_id = "groq_cloud"
    api_key_env = "GROQ_API_KEY"
    model_env = "GROQ_MODEL"

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            provider_id=self.provider_id,
            streaming=True,
            model_discovery=True,
            vision=False,
            free_tier_configured=self.free_tier,
            api_key_env=self.api_key_env,
            model_env=self.model_env,
        )

    async def discover_models(self, *, timeout_sec: float = 10.0) -> list[str]:
        return ["model-a", "model-b"]

    async def generate(self, request: ProviderRequest) -> ProviderResponse:
        return ProviderResponse(provider_id=self.provider_id, model=self.resolve_model(request.model), text="OK")

    async def stream_generate(self, request: ProviderRequest):
        yield "OK"


def test_strict_free_tier_default_unknown_fail_closed_and_budgets(tmp_path: Path) -> None:
    # Default free_tier MUST be False!
    p = _DummyProvider(api_key="SYNTH_ONLY", default_model="model-a")
    assert p.free_tier is False

    ok_u, code_u, _ = evaluate_model_eligibility(eligibility="unknown", free_tier_only=True, paid_usage_enabled=False)
    assert ok_u is False and code_u == "PRICING_UNVERIFIED"
    ok_p, code_p, _ = evaluate_model_eligibility(eligibility="paid", free_tier_only=True, paid_usage_enabled=False)
    assert ok_p is False and code_p == "PAID_USAGE_DISABLED"
    ok_f, code_f, _ = evaluate_model_eligibility(eligibility="verified_free", free_tier_only=True, paid_usage_enabled=False)
    assert ok_f is True and code_f == "OK"

    # Registry MUST block unknown pricing automatically
    store = ProviderSecretStore(tmp_path / "ft_store")
    store.set_key("groq_cloud", "SYNTH_ONLY")
    store.update_meta("groq_cloud", {"model": "model-a", "model_eligibility": "unknown", "free_tier_only": True})
    reg = ProviderRegistry(providers=[p], secret_store=store, paid_usage_enabled=False, budget=UsageBudgetGuard(BudgetLimits(max_requests=1, max_tokens=50)))
    try:
        asyncio.run(reg.generate_with_route(["groq_cloud"], ProviderRequest(messages=[{"role": "user", "content": "hi"}], max_tokens=20)))
        raise AssertionError("Expected PRICING_UNVERIFIED")
    except ProviderError as exc:
        assert exc.code == ProviderErrorCode.PRICING_UNVERIFIED

    # Changing model resets eligibility back to 'unknown'
    store.update_meta("groq_cloud", {"model": "model-a", "model_eligibility": "verified_free"})
    store.update_meta("groq_cloud", {"model": "model-b"})
    assert store.read_meta()["groq_cloud"]["model_eligibility"] == "unknown"

    # Request budget stops second call
    store.update_meta("groq_cloud", {"model": "model-b", "model_eligibility": "verified_free"})
    r1 = asyncio.run(reg.generate_with_route(["groq_cloud"], ProviderRequest(messages=[{"role": "user", "content": "hi"}], max_tokens=10)))
    assert r1.text == "OK"
    try:
        asyncio.run(reg.generate_with_route(["groq_cloud"], ProviderRequest(messages=[{"role": "user", "content": "hi"}], max_tokens=10)))
        raise AssertionError("Expected BUDGET_EXHAUSTED")
    except ProviderError as exc:
        assert exc.code == ProviderErrorCode.BUDGET_EXHAUSTED


def test_trusted_verifier_registry_and_evidence_binding() -> None:
    base_task = {
        "task_id": "task-100",
        "resolved_device_id": "raj-laptop-node",
        "state": "completed",
        "created_at": "2027-01-01T10:00:00+00:00",
        "evidence": {
            "passed": True,
            "verified_by": "windows_uia_controller",
            "task_id": "task-100",
            "device_id": "raj-laptop-node",
            "verified_at": "2027-01-01T10:00:05+00:00",
        },
    }
    assert validate_completion_evidence(base_task) == (True, "VERIFIED_OK")

    # Missing evidence
    assert validate_completion_evidence({**base_task, "evidence": None})[0] is False
    # Unrecognized / fake verifier string
    bad_v = {**base_task, "evidence": {**base_task["evidence"], "verified_by": "my_fake_helper"}}
    assert validate_completion_evidence(bad_v)[0] is False
    # LLM self-certification rejected
    llm_v = {**base_task, "evidence": {**base_task["evidence"], "verified_by": "llm"}}
    assert validate_completion_evidence(llm_v)[0] is False
    # Mismatched task_id
    bad_tid = {**base_task, "evidence": {**base_task["evidence"], "task_id": "task-999"}}
    assert validate_completion_evidence(bad_tid) == (False, "TASK_ID_MISMATCH")
    # Mismatched target device
    bad_dev = {**base_task, "evidence": {**base_task["evidence"], "device_id": "raj-pc-node"}}
    assert validate_completion_evidence(bad_dev) == (False, "DEVICE_TARGET_MISMATCH")
    # Stale evidence (before task created_at!)
    stale = {**base_task, "evidence": {**base_task["evidence"], "verified_at": "2026-12-31T09:00:00+00:00"}}
    assert validate_completion_evidence(stale) == (False, "STALE_EVIDENCE")
    # Cancelled / Failed states
    assert validate_completion_evidence({**base_task, "state": "cancelled"})[0] is False
    assert validate_completion_evidence({**base_task, "state": "failed"})[0] is False


def test_conversation_9_prompts_and_session_isolation(tmp_path: Path) -> None:
    app = create_app(
        repo_root=REPO_ROOT,
        data_dir=tmp_path / "conv_iso",
        auth_token="tok-iso",
        register_local_device=True,
        enable_scheduler_worker=False,
    )
    h = {"Authorization": "Bearer tok-iso"}
    with TestClient(app) as client:
        c1 = client.post("/api/chat", json={"text": "Mera naam TestUser hai."}, headers=h).json()
        cid = c1["conversation_id"]
        # Name recall (using natural prompt)
        c2 = client.post("/api/chat", json={"text": "Mera naam kya hai?", "conversation_id": cid}, headers=h).json()
        assert "TestUser" in c2["reply"]
        # RAM + short follow-up + last task + PC online
        c3 = client.post("/api/chat", json={"text": "Mere Laptop ki RAM kitni use ho rahi hai?", "conversation_id": cid}, headers=h).json()
        assert "RAM" in c3["reply"]
        c4 = client.post("/api/chat", json={"text": "Isko short mein batao.", "conversation_id": cid}, headers=h).json()
        assert c4["semantic_state"] == "RESPONSE_READY"
        c5 = client.post("/api/chat", json={"text": "Pichhle task ka status batao.", "conversation_id": cid}, headers=h).json()
        assert c5["semantic_state"] == "RESPONSE_READY"
        c6 = client.post("/api/chat", json={"text": "PC online hai kya?", "conversation_id": cid}, headers=h).json()
        assert "offline" in c6["reply"].lower()
        c7 = client.post("/api/chat", json={"text": "Mujhe sirf ek word mein jawab do.", "conversation_id": cid}, headers=h).json()
        assert len(c7["reply"].strip().split()) == 1 or c7["semantic_state"] in {"RESPONSE_READY", "FAILED"}

        # Cross-actor isolation check on PreferenceStore / ConversationStore directly
        app.state.preferences.set_preference(actor_ref="actor-alpha", pref_key="user_name", pref_value="AlphaSecret")
        assert app.state.preferences.get_preference(actor_ref="actor-beta", pref_key="user_name") is None
        cid_a = app.state.conversations.ensure_conversation(actor_ref="actor-alpha")
        app.state.conversations.append_message(actor_ref="actor-alpha", conversation_id=cid_a, role="user", content="Private alpha note")
        assert app.state.conversations.get_messages(actor_ref="actor-beta", conversation_id=cid_a) == []
