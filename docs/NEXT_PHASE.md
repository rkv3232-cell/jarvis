# Next Engineering Phase (`v0.7.3` / Phase 06B-7 — Visual Upgrade, GPU Reuse & Live Cloud Smoke)

## Completed in `v0.7.2` (Phase 06B-6)
- **Strict Free-Tier & Budget Policy (`providers/free_tier_policy.py`):** Flipped `BaseCloudProvider` default to `free_tier=False`; fail-closed `unknown` (`PRICING_UNVERIFIED`) & `paid` (`PAID_USAGE_DISABLED`); model change resets eligibility to `unknown`; bounded `UsageBudgetGuard` (`20 req / 16,000 tok`).
- **Trusted Verifier Registry (`core/verification_policy.py`):** Explicit `TRUSTED_VERIFIERS` allowlist with `task_id`, `device_id`, and freshness (`verified_at >= created_at`) binding. Read-only `is_last_task_status` returns `RESPONSE_READY`.
- **First-Run Setup UX & Companion OS IPC:** Added `AI setup required` banner, `Model Eligibility` selector, budget counter, `jarvis:pet:inspect`, and `jarvis:window:action` (`minimize`/`restore`).
- **Extended Soak & Verification:** **`75/75` pytest PASS**, **`14/14` `e2e_soak_stability.py` PASS** (`100` local chats in `1.65 s`, `0` remaining child processes, `0.0%` idle root CPU), **`13/13` `e2e_v070_3d_runner.py` PASS**, **`18/18` `e2e_electron_runner.py` PASS**, **`npm audit`: `0`**.

## Phase 06B-7 Plan — Visual Upgrade & Hardening
1. **3D Robot Proportions & Richer Expressions:** Refine head/torso/limb ratios, add smoother brow/eyelid micro-expressions, subtle idle head-tilt variation, and richer mouth sync ready for future cloud TTS `audioLevel`.
2. **GPU Context Reuse (Soak Finding Fix):** Address the `+127.95 MB` Chromium GPU-process RSS climb observed over `30×` rapid `3D ↔ 2D` remounts ([STABILITY_SOAK_REPORT.md](STABILITY_SOAK_REPORT.md)) via persistent WebGL canvas hiding or explicit `WEBGL_lose_context` disposal, then re-run `e2e_soak_stability.py` to confirm flat GPU RSS.
3. **HUD & Dashboard Polish:** Refine 12-area Capability Dashboard cards, provider setup visual hierarchy, and spacing across Dock / HUD / Focus / Cockpit / Minimal layouts.
4. **Original Desktop Feature Recovery:** Audit any remaining useful interactions from original JARVIS 08 backups (read-only) that fit the current safe architecture without duplicating business logic.
5. **Live Cloud Smoke (`LIVE_API` — Owner Action):** Owner saves a valid free-tier key (`Groq` / `Gemini AIza...` / `OpenRouter`) in **Config (`Ctrl+5`) → AI Providers (Secure Vault)** → `Discover Models` → set `verified_free` → `Save Securely` → `Test Gen`.
6. **Future Cutover (RAJ PC Online):** Portable `.exe` build on RAJ PC (`E:`), dual-machine `Laptop ↔ RAJ PC` live verification, optional cloud STT/TTS push-to-talk, and single Telegram receiver cutover.
