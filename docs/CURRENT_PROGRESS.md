# JARVIS v0.7.2 — Current Progress Checkpoint (Phase 06B-6 COMPLETE)

- **Version:** Desktop + Core **`v0.7.2`** (`Electron 45.8.3` + `Three.js 0.188.0` + `windows_dpapi` Vault)
- **Completed `v0.7.2` Milestones:**
  - **Strict free-tier enforcement** (`providers/free_tier_policy.py`): `free_tier=False` default, `unknown` fail-closed (`PRICING_UNVERIFIED`), `paid` blocked (`PAID_USAGE_DISABLED`), model change resets eligibility to `unknown`, session budget guard (`20 req / 16k tok`).
  - **Trusted verifier allowlist & evidence binding** (`core/verification_policy.py`): `VERIFIED_COMPLETE` gated strictly on `TRUSTED_VERIFIERS`, `passed=True`, `task_id`, `device_id`, and freshness; read-only `is_last_task_status` returns `RESPONSE_READY`.
  - **First-run Provider Setup UX & OS Companion IPC:** `AI setup required` notice, `Model Eligibility` selector, budget readout, `jarvis:pet:inspect`, `jarvis:window:action`.
  - **Natural Hinglish routing & isolation:** `"Mera naam <X> hai."`, `"Isko short mein batao."`, `"PC online hai kya?"` + verified cross-actor store isolation.
  - **Verification:** **`75/75` pytest PASS**, **`14/14` `e2e_soak_stability.py` PASS**, **`13/13` `e2e_v070_3d_runner.py` PASS**, **`18/18` `e2e_electron_runner.py` PASS** (`npm audit`: `0`). Live Cloud AI `LIVE_API` honestly **`BLOCKED`**.
  - **Honest Soak Finding:** `0` child leaks, `0.0%` idle root CPU, `100` local chats in `1.65 s`, flat pet/theme RSS; GPU process grew `+127.95 MB` on `30×` rapid `3D ↔ 2D` remounts (`235.72 MB` settled) → tracked for Phase 06B-7.
