# JARVIS v0.7.1 — Current Progress Checkpoint (Phase 06B-5 COMPLETE)

- **Version:** Desktop + Core **`v0.7.1`** (`Electron 45.8.3` + `Three.js 0.188.0` + `windows_dpapi` Vault)
- **Completed `v0.7.1` Milestones:**
  - Secure DPAPI-backed **AI Provider Settings UI** (`Groq` / `Google Gemini` / `OpenRouter`), masked input cleared on submit, `Discover Models`, `Test Conn`, `Test Gen`, enable/priority/free-tier-only guard, confirm-gated remove.
  - Fixed false `VERIFIED OK`: ordinary chat → **`RESPONSE READY`**, document Q&A → **`DOCUMENT ANSWER`**, **`VERIFIED COMPLETE`** strictly verifier-only!
  - Explicit provenance badges (`LIVE CLOUD` vs `QA FIXTURE` vs `LOCAL DETERMINISTIC` vs `DOCUMENT RETRIEVAL`) + `AI Configuration Required` default.
  - Truthful 12-area **Capability Dashboard** (`/api/capabilities/dashboard`).
  - Verified companion controls (mute/unmute, quick command, always-on-top, edge dock, click-through recovery, hide).
  - **`72/72` pytest PASS** + **`18/18` Electron E2E PASS** + **`13/13` 3D/Companion E2E PASS** (`npm audit`: `0`).
