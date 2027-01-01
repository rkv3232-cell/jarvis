# JARVIS v0.9.0 — Current Progress Checkpoint (Phase 07 COMPLETE)

- **Version:** Desktop + Core **`v0.9.0`** (`Electron 45.8.3` + `Three.js 0.188.0` + `windows_dpapi` Vault)
- **Key `v0.9.0` Achievements:**
  - **Privacy Fixed (`core/cloud_privacy.py`):** Default `local_only` (zero auto-enable!), `private_session`, secret/OTP/Aadhaar regex block, outbound recorder tests proving zero leaks on `/api/chat` & `/api/chat/stream`.
  - **Model Registry, 12-Req Benchmark & Intelligent Router:** Preserved working default `liquid/lfm-3-1.7b:free` (`68/100`), benchmarked `nvidia/nemotron-3.5-lightning:free` (`reasoning:false` non-stream: **`863 ms`**, valid JSON **`1930 ms`**, **`87/100`**). Fixed `stream=true + reasoning:false` HTTP `400` in `openrouter_provider.py` (awaits next budget for live re-verify).
  - **Safe Markdown Chat UI & Model Intelligence HUD:** Zero-dependency XSS-proof `SafeMarkdown.tsx`, syntax highlighting, tables, `Copy Code`, safe/blocked links, `You / Edit`, expandable `Details`, `Regen`, amber `PRIVATE SESSION • LOCAL` 3D state.
  - **Verification:** **`79/79` pytest** (clean run confirming), **`5/5` non-live `e2e_v090`**, **`14/14` soak (`58 FPS`, `baseline 407.30` → `peak/end 477.83` → `post_settling 470.63 MB`)**, **`13/13` 3D E2E**, **`18/18` core Electron E2E**.
