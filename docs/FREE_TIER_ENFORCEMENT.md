# JARVIS v0.7.2 — Strict Model-Level Free-Tier Enforcement

> Closes the `v0.7.1` gap where `BaseCloudProvider.__init__` defaulted `free_tier=True`.

## Policy Rules (`providers/free_tier_policy.py`)
1. **Fail-Closed Default:** `BaseCloudProvider.__init__` now defaults to **`free_tier: bool = False`**. Providers must explicitly opt in to verified free-tier status.
2. **Explicit Model-Level Eligibility (`EligibilityStatus`):**
   - `unknown` — **Blocked automatically** whenever `free_tier_only=True` OR `paid_usage_enabled=False` → error code **`PRICING_UNVERIFIED`**.
   - `paid` — **Blocked automatically** whenever `free_tier_only=True` OR `paid_usage_enabled=False` → error code **`PAID_USAGE_DISABLED`**.
   - `verified_free` — Explicitly eligible for free-tier-only generation and streaming.
3. **Model Change Invalidates Eligibility:** In `providers/secret_store.py`, updating `model` to a new ID automatically resets `model_eligibility` back to **`unknown`** unless re-validated in the same request.
4. **Discovery != Generation Proof:** A configured API key or passing `/models` discovery does **not** prove free entitlement or working generation.
5. **Bounded Session Budgets (`UsageBudgetGuard`):**
   - Default limits: **`max_requests = 20`**, **`max_tokens = 16000`**.
   - Enforced in **both** `ProviderRegistry.generate_with_route()` and `stream_with_route()`, plus `/api/providers/{id}/test-generation` → error code **`BUDGET_EXHAUSTED`**.
   - Retries cannot silently multiply billable usage.
6. **Zero Paid Fallback:** `paid_usage_enabled` defaults to `False` everywhere. `live_ready_count` in `GET /api/providers/config` requires `has_key && model && model_eligibility === "verified_free" && last_error_code !== "INVALID_CREDENTIALS"`.

## Verification
- Automated proof: `tests/test_phase6b6_hardening.py::test_strict_free_tier_default_unknown_fail_closed_and_budgets` and `tests/test_phase6b5_truthful_providers.py`.
