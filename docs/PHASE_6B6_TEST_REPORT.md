# JARVIS v0.7.2 — Phase 06B-6 Test Report (Production Hardening, Soak & Companion OS Proof)

- **Version:** Core + Desktop **`v0.7.2`** (`Electron 45.8.3` + `Three.js 0.188.0` + `windows_dpapi` Vault)
- **Previous Baseline:** `v0.7.1` (`e13699c`)
- **Live Cloud AI (`LIVE_API`):** **`BLOCKED`** (No valid free-tier key configured; `GEMINI_API_KEY` returns `INVALID_CREDENTIALS` HTTP `400 API_KEY_INVALID`; `GROQ_API_KEY` and `OPENROUTER_API_KEY` missing; zero paid calls made).

## Summary of Test Suites Executed

| Suite | Result | Duration / Scope | Execution Note |
| :--- | :---: | :---: | :--- |
| Desktop TypeScript + Vite build (`tsc --noEmit && vite build`) | **PASS** | `3.99 s`, `0` TS errors | Main `288.45 kB` (`89.27 kB` gz); lazy 3D `595.06 kB` (`152.12 kB` gz) |
| Full Python suite (`pytest -q`) | **`75/75 PASS`** | `42.94 s`, `1` upstream deprecation warning | Final post-edit run (`task-22123`) |
| `tests/e2e_soak_stability.py` (OS Companion + Extended Soak) | **`14/14 PASS`** | `50 s`, real Electron `45.8.3` | Final post-edit run (`task-22128`) |
| `tests/e2e_v070_3d_runner.py` (3D Robot + Fallback + Restart) | **`13/13 PASS`** | `49 s`, real Electron `45.8.3` | Run in `v0.7.2` (`task-22059`) before 2-line `intent_router`/`conversation_engine` patch |
| `tests/e2e_electron_runner.py` (Core Desktop + Stream + UIA) | **`18/18 PASS`** | `29 s`, real Electron `45.8.3` | Run in `v0.7.2` before 2-line `intent_router`/`conversation_engine` patch |

## What Was Hardened in `v0.7.2`
1. **Strict Model-Level Free-Tier Protection (`providers/free_tier_policy.py`):**
   - `BaseCloudProvider.__init__` flipped from `free_tier=True` to **`free_tier=False`**.
   - `unknown` pricing fails closed (`PRICING_UNVERIFIED`); `paid` blocked (`PAID_USAGE_DISABLED`).
   - Model changes reset `model_eligibility` back to `unknown` inside `ProviderSecretStore`.
   - `UsageBudgetGuard` (`max_requests=20, max_tokens=16000`) enforced on generate, stream, and test-generation (`BUDGET_EXHAUSTED`).
2. **Trusted Verifier Registry & Evidence Binding (`core/verification_policy.py`):**
   - `VERIFIED_COMPLETE` now requires an exact `TRUSTED_VERIFIERS` allowlist match, `evidence.passed is True`, matching `task_id` / `device_id`, and non-stale `verified_at >= task.created_at`.
   - Read-only `is_last_task_status` queries in `core/conversation_engine.py` return `RESPONSE_READY` while preserving real `task` evidence in the payload.
3. **First-Run Provider Setup UX (`ProviderSettingsSection.tsx`):**
   - Prominent `AI setup required` notice (`data-testid="first-run-ai-notice"`), `Model Eligibility` selector, and live session budget display.
4. **OS-Level Companion Inspection IPC (`desktop/electron/main.cjs` & `preload.cjs`):**
   - Added `jarvis:pet:inspect`, `jarvis:window:action` (`minimize`/`restore`), and explicit `opts.x`/`opts.y` bounds positioning with duplicate-window prevention.
5. **Natural Hinglish Routing (`core/intent_router.py`):**
   - Recognizes `"Mera naam TestUser hai."` without mandatory `"yaad rakho"`, `"Isko short mein batao."`, and `"PC online hai kya?"`.
6. **Cross-Actor / Session Isolation:**
   - Verified `PreferenceStore` and `ConversationStore` isolate `actor-alpha` vs `actor-beta` in `tests/test_phase6b6_hardening.py`.

## Fixes Applied During Verification
- Updated synthetic mock `GroqProvider` / `GeminiProvider` constructors in `tests/test_phase3_engine.py` and `tests/test_phase6a_hardening.py` to pass `free_tier=True` explicitly (matching the new fail-closed default).
- Added natural name-save, `isko short`, and `pc online` patterns in `core/intent_router.py`.
- Updated `core/conversation_engine.py` so read-only `is_last_task_status` queries emit `RESPONSE_READY` instead of `VERIFIED_COMPLETE`.
- Moved `soak_10_reconnect_probes = "PASS"` in `tests/e2e_soak_stability.py` strictly after the 10-iteration loop completes.
