# RAJ Jarvis Stack — Day / Night Agent Session Log

---

## 2026-12-31 — Day Agent (Main PC)
- Verified RAJ PC (`i9-14900K`, `31.77 GB RAM`, `Intel UHD Graphics`, `E:` `132.34 GB` free) and cloned `hermes-agent/`, `openclaw/`, `NOCA/`, `NemoClaw/`. Skipped archived `UI-TARS-desktop` (CVE-2026-81735).

## 2027-01-02 — Night Agent (Laptop) — Phase 09C (`v1.0.0-rc4` Real Windows UIA, Public Docs Browser, Split Cancellation & RAJ PC Prep)
- **Empirical `hi-IN` Locale Discovery:** Probed live Win11 Hindi Notepad (`'अनामांकित - नोटपैड'`, `RichEditD2DPT`) and Calculator (`'कैल्क्यूलेटर'`, `'प्रदर्शन 10,992 है'`, language-independent `AutomationId`s).
- **Real Apps & Safe Separation:** **`real_calculator` `LIVE_E2E PASS`** (`2401.04 ms`, `458×24=10992`, `125+375=500`, `1000÷4=250`, Clear, focus abort, `actions_after_cancel=0`, clean close). **`real_notepad` `BLOCKED` safely** (`EXISTING_NOTEPAD_SESSION_AMBIGUOUS`) to protect restored user tab `JARVIS_FULL_AUDIT_HINGLISH.txt` (zero QA Editor substitution!).
- **Public Read-Only Browser (`docs.python.org`):** Isolated Playwright (`3106.04 ms`, `read_only_guard_verified=true`, same-site link, summary, `go_back`, 2-tab lifecycle, `0` errors).
- **Hardened Cancellation & Target Guard:** Split-latency `ActionCancellationController` (`pause`/`resume`, `signal=0.009–0.037 ms`, `stop=0.0 ms`, `cleanup=687–735 ms`, `actions_after_cancel=0`), `TargetGuard`, `ScreenCapture v2` (`120×80` crop, `78.62%` `pixel_diff_only`, a11y metadata, `CLOUD_VISION: BLOCKED`).
- **NL Hinglish Actions, `Ctrl` Panel `v1.0.0-rc4` & RAJ PC Scripts:** Added `REAL_APP` vs `QA_FIXTURE` vs `BOUNDARY_ONLY` matrix + Pause/Retry/Target badge; updated `raj_pc_{preflight,setup_launcher,discover_agents}.ps1` (`PARSE_ERRORS=0`, dry-run verified).
- **Verification (0 live LLM calls):** `npm run build` (`1.97s`), **`102/102` pytest** (`55.00s`), **`5/5` `e2e_v100rc4_computer_ui`**, **`4/4` `e2e_v100`**, **`5/5` `e2e_v090`**, **`13/13` 3D**, **`18/18` Electron (`462 ms` cold, `152 ms` first chunk)**, **`14/14` soak (`60 FPS`, `424.54 → 529.43 → 504.87 MB`, `procs: 4`, `0` leaks)**.
- **Next Step:** Phase 10 RAJ PC dual-machine deployment + clean-session real Notepad run (`docs/NEXT_PHASE.md`).

## 2027-01-02 — Night Agent (Laptop) — Phase 09B (`v1.0.0-rc3` Computer-Use, Screen Vision & Workflows A–E)
- **Live `AUTO` Nemotron Verification (`2/2` exact cap):** Coding (`14006.1 ms`) + 2-line follow-up (`10610.9 ms`) both auto-routed & rendered **`Cloud • nemotron-3.5-lightning:free`** in real Electron (zero `EMPTY_RESPONSE`).
- **Unified `computer_use/` + `Ctrl` Panel:** Built `contracts`, `cancellation` (`0.008 ms` signal), `scoped_files`, `screen_privacy` (Aadhaar/banking/OTP earliest block, continuous capture `OFF`, cloud vision `BLOCKED`), `window_inspector`, `screen_capture` (one-shot `PrintWindow` + pixel diff + discard), `workflows` A–E, and `service` (wired into `/api/computer/*`, Electron allowlist, Emergency Stop, and `ComputerControlPanel.tsx`).
- **Verification:** `npm run build` (`1.85s`, `0` TS errors), **`98/98` pytest** (`40.37s`), **`5/5` `e2e_v100rc3_computer_ui`** (WF-A `186.58 ms`, WF-C `2791.59 ms`, WF-D `78.62%` diff, cancel `0.008 ms`), **`4/4` `e2e_v100`**, **`5/5` `e2e_v090`**, **`13/13` 3D**, **`18/18` Electron (`149.62 ms` first chunk)**, **`14/14` soak (`56 FPS`, `423.75 → 524.06 → 502.67 MB`, `procs: 4`, `0` leaks)**.
- **Next Step:** Phase 10 RAJ PC dual-machine deployment (`docs/NEXT_PHASE.md`).

## 2027-01-02 — Night Agent (Laptop) — Phase 09A (`v1.0.0-rc2` Prompt, Groq STT & RAM Optimization)
- **`EMPTY_RESPONSE` Root Cause & Fix:** OpenRouter metadata proved `liquid/lfm-3-1.7b:free` `reasoning.mandatory: True` vs `nemotron` `False`. Added compact model-aware `core/prompt_builder.py`, single pre-output buffered fallback, and fixed `AUTO` `target_model_id` forwarding in `core/conversation_engine.py`. Electron desktop `liquid` passed `5/6` (`915–6472 ms`, Hinglish + Python code + JSON; `REQ 5` caught the `AUTO` forwarding bug).
- **Groq Free-Tier STT Live:** Migrated owner-authorized `GROQ_API_KEY` into Windows DPAPI vault (`openrouter_cloud` untouched). Live `whisper-large-v3-turbo` (`3/3`, `100 RPD` Free Tier headers): EN `1.00`, mixed tech `0.80`, Hinglish-via-en-TTS `0.50` (native Hindi `NOT_RUN`; Sarvam `402` respected). Added `SYSTEM_NATIVE_READY`, `HINDI_VOICE_UNAVAILABLE`, `STT_UNAVAILABLE`, `MIC_PERMISSION_REQUIRED` badges + enhanced speech formatter.
- **RAM & Event-Loop Fixes:** Lazy `enumerateDevices()` + lazy engines + `3s` idle `AudioContext.close()` cut cold RAM **`590.72 → 383.24 MB`** (`audio_utility: 0.0 MB`), soak **`423.71 → 549.66 → 473.85 MB`** (`procs: 4`, **`60 FPS`**). Removing sync PowerShell `GetInstalledVoices()` (`2061.8 ms`) from `capabilities_dashboard()` cut `desktop_first_visible_ms` **`1483 → 153.72 ms`** (`9.6×` faster!).
- **Verification:** `npm run build` (`0` errors), **`94/94` pytest**, **`4/4` `e2e_v100` (`peak=0.3145`)**, **`5/5` `e2e_v090`**, **`13/13` 3D**, **`18/18` Electron**, **`14/14` soak (`0` leaks)**.
- **Next Step:** Phase 09B screen understanding & safe computer-use architecture + RAJ PC cutover (`docs/NEXT_PHASE.md`).

## 2027-01-01 — Night Agent (Laptop) — Phase 08 (`v1.0.0-rc1` Voice Integration Candidate)
- **Live OpenRouter Streaming Re-Verification (`4/4` exact budget):** `REQ 1/4` `liquid/lfm-3-1.7b:free` (`15` chunks, `2689.1 ms`) & `REQ 2/4` `nvidia/nemotron-3.5-lightning:free` (`6` chunks, `5691.3 ms`) PASS (HTTP `400` fixed!). `REQ 3/4` & `4/4` desktop full `SOUL.md` stream returned honest `EMPTY_RESPONSE` (reasoning consumed `512`/`1024` tokens).
- **Voice Subsystem (`voice/` + `desktop/src/voice/`):** Real OS-native Windows SAPI TTS (`Microsoft David Desktop`, `Zira`), real PCM WAV RMS envelope + Web Audio `GainNode` + `AnalyserNode` (`600ms` decode timeout + `40ms` pump), strict WAV validation, Markdown/emoji/secret/OTP/Aadhaar speech redaction, separate `explicitAudioConsent` gate (`retain_raw_audio: false`), monotonic push-to-interrupt cancellation, `VoiceSettingsSection`, `ChatPanel` Voice Bar + editable transcript, real 3D robot `audioLevel` sync (`peak=0.0964`). `LIVE_STT: BLOCKED` (Sarvam unconfirmed / prior `402`), wake-word `DISABLED_POLICY`, cloning `ON HOLD`.
- **Verification:** `npm run build` (`0` TS errors), **`87/87` pytest**, **`4/4` non-live `e2e_v100`**, **`5/5` non-live `e2e_v090`**, **`13/13` 3D**, **`18/18` Electron**, **`14/14` soak (`56 FPS`, `590.72 → 675.21 → 674.03 MB`, `0` leaked procs)**.
- **Next Step:** Phase 09 compact desktop prompt / buffered `reasoning:false`, RAJ PC cutover (`docs/NEXT_PHASE.md`).

## 2026-12-31 — Night Agent (Laptop) — Phase 0 + 1 (`ddf82ec`)
- PRD v1.0 foundation, L1–L4 `PolicyEngine`, cloud-first `ModelRouter`, 10 `SKILL.md` specs, portable doctor scripts (`16/16 PASS`).

## 2026-12-31 — Night Agent (Laptop) — Prompt 02 (`d94cd49`, `v0.2.0`)
- Legacy `jarvis-unified-brain` commit `3423d70` audited isolated (`HEAD f6d9450`). Built durable SQLite `TaskJournal`, `DeviceRegistry`, `NativeWindowsAdapter` (live Calculator `1462.4 ms`), `AppMemoryStore`, `CommandOrchestrator`, FastAPI Core (`11/11 PASS`).

## 2026-12-31 — Night Agent (Laptop) — Prompt 03 (`b8d9df4`, `v0.3.0`)
- Fixed remote target binding (`REMOTE_TRANSPORT_UNAVAILABLE` / `TARGET_CONFLICT` / `REMOTE_EVIDENCE_MISMATCH`). Added `providers/`, `memory/`, `documents/`, `channels/telegram/`, `ConversationEngine`, `scripts/jarvis_chat.py`, `5/10` skills (`8/8 PASS`, `35/35` total).

## 2026-12-31 — Night Agent (Laptop) — Prompt 04 (`v0.4.0`)
- **Performance Optimization (`core/sqlite_pool.py`):** Warm 30-run benchmarks: `/health` median `2.87 → 2.16 ms` (P95 `4.04 ms`), `/api/commands` median `103.74 → 6.84 ms` (**`15.2×`**), `/api/chat` median `132.71 → 7.60 ms` (**`17.5×`**).
- **Telegram Network Layer:** `channels/telegram/{client,runner}.py` (real async HTTP client, `getMe`, `getWebhookInfo`, `getUpdates`, `sendMessage`, `editMessageText`, `answerCallbackQuery`, file downloads, `retry_after`, exclusive `ReceiverLock`, opt-in only) + `scripts/{start,stop,telegram_doctor}.ps1`.
- **RemoteTransport & Multi-Device Mesh:** `devices/{pairing,connection_health,command_dispatcher,remote_transport,node_connection,node_runtime}.py` + `WS /ws/node` + `scripts/{start,stop,node_doctor}.ps1`. Real **3-process localhost integration test** (`Brain` + `PC` + `LAPTOP`) **PASS**.
- **Documents, Scheduler, Skills & Provider Doctor:** Verified all 7 formats (`TXT`, `MD`, `CSV`, `JSON`, embedded `PDF`, `DOCX`, `XLSX`) + CSV `Header=Value` fix + `POST /api/documents/upload`; `core/scheduler.py`; `scripts/provider_doctor.py`; `10/10` skills registered (`9` ready, `1` honestly blocked `research-brief`).
- **Verification:** `16/16` + `11/11` + `8/8` + `6/6` = **`41/41 PASS, 0 FAIL, 0 SKIPPED`**; all `10/10` `.ps1` scripts `PARSE_ERRORS=0`.
- **Docs Updated:** `README.md`, `SESSION_LOG.md`, `docs/{API_REFERENCE,ARCHITECTURE,CURRENT_PROGRESS,DEVICE_PROTOCOL,NEXT_PHASE,PERFORMANCE_REPORT,PHASE_4_TEST_REPORT,PROVIDER_SETUP,RAJ_PC_SETUP,REPOSITORY_COMPARISON_V04,TELEGRAM_SETUP,THIRD_PARTY_INTEGRATION_BLUEPRINT}.md`.
- **Next Step:** Phase 5 on physical RAJ PC (`docs/NEXT_PHASE.md`).

## 2026-12-31 — Night Agent (Laptop) — Prompt 05 (`v0.5.0`)
- **Issue A (Telegram Status):** Added `channels/telegram/status_store.py`; wired live lifecycle states (`disabled`..`polling`/`stale`/`conflicted`/`failed`) and `last_poll_age_sec` into `runner.py`, `adapter.py`, and `core/api.py`.
- **Issue B (Scheduler Worker):** Added `core/scheduler_worker.py` (single-owner lock, zero busy waiting) + atomic `status='firing'` claim in `core/scheduler.py`; wired into FastAPI lifespan with `POST /api/reminders` & `GET /api/scheduler/status`.
- **MCP `stdio` Server:** Added zero-dependency `mcp_server/server.py` (16 narrow typed tools, JSON-RPC 2.0 `stdio`, Policy + TaskJournal + Verifier, real child-process pipe test PASS).
- **Agent & CUA Boundaries:** Added `core/delegation_guard.py`, `adapters/{hermes_adapter,openclaw_adapter,external_cua}.py`, `scripts/raj_pc_discover_agents.ps1`.
- **Playwright Browser & Windows QA Editor:** Added `adapters/browser_playwright.py` + `tests/fixtures/qa_site.html` (real cached `chromium-1148` E2E PASS); extended `adapters/native_windows.py` with `get_foreground_window_info` & `run_qa_editor_marker_flow` (focus-change abort guard PASS).
- **Research Backend:** Added `research/service.py` (RSS/Atom + approved URLs, DOCTYPE/ENTITY & SSRF/redirect guards, dedup), wired into `research-brief` & `POST /api/research/fetch`.
- **Verification & Benchmark:** `49/49 PASS` (`16+11+8+6+8`, `0 FAIL`, `0 SKIPPED`), `11/11` `.ps1` scripts `PARSE_ERRORS=0`. Warm `n=30`: `/health` median `1.56 ms`, `/api/commands` median `6.05 ms`, `/api/chat` median `6.42 ms`, RSS `55.35 MB`.
- **Next Step:** Phase 6 on physical RAJ PC (`docs/NEXT_PHASE.md`).

## 2026-12-31 — Night Agent (Laptop) — Prompt 06A (`v0.5.1` Production Hardening)
- **SQLite Pool Leak Fixed:** Rewrote `core/sqlite_pool.py` (thread-ID ownership, per-entry `RLock`, generation tracking, rollback before close, loud errors, `is_closed`/`reopen()`). Original repro now raises `ProgrammingError`/`RuntimeError` and clears Windows `WinError 32`.
- **Real External Windows UIA:** Added `adapters/windows_uia.py` controlling an empty external Win32 `Edit` process via COM `IUIAutomation` `ValuePattern` (zero self-writing target, cross-verified readback, cancel & focus-change guards). Old Tkinter flow relabeled `fixture_self_test=True`.
- **Official MCP SDK `2.4.1` Interop:** Installed `mcp 2.4.1` in isolated QA venv on `D:` (leaving `C:` untouched); verified live `ClientSession` handshake, 16 tools, `TaskJournal` correlation, error handling, and clean shutdown.
- **Skills, Docs, Memory, Providers, Telegram:** Honest capability matrix (`10` local / `7` `full_capability_ready`); fixed ISO-date `_ARITH_RE` bug + headings/tables/conflict detection in `documents/`; verified all 5 backup DB schemas read-only (`RO_WRITE_BLOCKED: True`, zero data dumped); fixed `/api/chat` & `/api/chat/stream` `cloud_route` wiring + added `scripts/configure_provider.py`; verified all 15 Telegram commands via mock receiver (`v0.5.1`); documented recovered desktop snapshots (`docs/DESKTOP_RECOVERY_REPORT.md`); added `scripts/raj_pc_preflight.ps1` + `scripts/raj_pc_setup_launcher.ps1`.
- **Verification & Benchmark:** **`57/57 PASS`** (`0 FAIL, 0 SKIPPED`), **`13/13` `.ps1` `PARSE_ERRORS=0`**, startup `288.61 ms`, shutdown `31.12 ms`, RSS `55.66 MB`, zero `WinError 32`.
- **Next Step:** Phase 6B live RAJ PC deployment (`docs/NEXT_PHASE.md`).

## 2026-12-31 — Night Agent (Laptop) — Prompt 06B-1 (`v0.6.0` Desktop Reconstruction)
- **Recovered & Reconstructed `desktop/`:** React 19 + TS + Vite + hardened Electron `35.7.5` (`contextIsolation`, `nodeIntegration: false`, `sandbox: true`, allowlisted IPC proxy, zero secrets in renderer/`localStorage`, private camera OFF). Preserved recognizable **J.A.R.V.I.S 08 Vector Canvas Orb** (`7` states + Low-CPU/hidden pause), Dark/Light theme, `HUD/Dock/Focus/Cockpit` modes, and floating companion pet (`hud.html`).
- **Corrupt Binary Catch & Clean Install:** Detected stripped `D:\AI-Assistant-App` skeleton missing `resources.pak`; installed healthy official `electron@35.7.5` inside `desktop/` with caches strictly on `D:` (`C:` untouched at `6.15 GB` free).
- **Launchers:** Added `scripts/{desktop_doctor,start_desktop,stop_desktop}.ps1` (reuses compatible running backend, rejects corrupt Electron).
- **Verification & Metrics:** `tsc --noEmit && vite build` **PASS** (`2.35s`, `260.85 kB` JS / `80.96 kB` gzip); **`61/61` pytest PASS**; **`16/16` `.ps1` `PARSE_ERRORS=0`**; **`18/18` real Electron `35.7.5` E2E PASS** via CDP (`startup=1530.8 ms`, `tree RSS=405.2 MB`, `shutdown=133.93 ms`); **7 sanitized screenshots** saved locally in `docs/DESKTOP_SCREENSHOTS/` (gitignored).
- **Next Step:** Phase 06B-2 (SSE streaming UI, `/ws/tasks` push, portable `.exe` on RAJ PC) + live dual-machine cutover.

## 2027-01-01 — Night Agent (Laptop) — Prompt 06B-2 (`v0.6.1` Streaming, WS Push & Gap-Closed E2E)
- **Genuine Progressive Streaming:** Replaced buffered 48-char split with real incremental `ProviderRegistry.stream_with_route()` → `ConversationEngine.stream_message()` → FastAPI `/api/chat/stream` → Electron `main.cjs` (`AbortController`) → `ChatPanel` (`Stop Gen`, `TTFT` badge, mid-stream/cancel guards, `buffered` fallback label).
- **Real-Time `WS /ws/tasks`:** Added RFC 6455 Bearer-authenticated WS client in `main.cjs` (bounded backoff, dedup, `did-finish-load` status sync, snapshot reconcile, polling fallback only when disconnected).
- **Cloud Probe & Avatar Audit:** `GEMINI_API_KEY` discovery returned `PROVIDER_UNAVAILABLE` (`LIVE_API` honestly `BLOCKED`); `GROQ`/`OPENROUTER` missing. `0` `.glb/.gltf` 3D avatar files in approved backups (`docs/AVATAR_RECOVERY.md`).
- **Conversation & UIA Wiring:** Added name save/recall, previous task status, PC offline truth check, shorten follow-up; wired safe Win32 UIA QA Editor button in `TasksPanel` + fixed nested `t.evidence` display.
- **Verification & Metrics:** **`65/65` pytest PASS**; desktop build **`1.60 s`**; **`16/16` gap-closed real Electron `35.7.5` E2E PASS** (backend-verified Emergency Stop, Offline PC, Win32 UIA, full backend restart memory recall, zero synthetic secret leaks!). Cold startup **`1001.8 ms`**, tree RSS **`401.62 MB`**, `TTFT` **`82 ms`**.
- **Next Step:** Phase 06B-3 (`docs/NEXT_PHASE.md`).

## 2027-01-01 — Night Agent (Laptop) — Phase 06B-3 (`v0.6.2` Electron 45, Provider Diagnosis, Stop Closure & Avatar Interface)
- **Dependency Maintenance:** Upgraded `electron` `35.7.5 → 45.8.3` (`npm audit`: **`47 → 0`**, `-59` packages, SHA-256 verified zip on `D:`). Documented Electron 45 removal of automatic `postinstall` (`node node_modules/electron/install.js`).
- **Gemini Diagnosis:** Diagnosed `GEMINI_API_KEY` (`len=14`, `starts_with_AIza=False`) → HTTP `400 INVALID_ARGUMENT (API_KEY_INVALID)`. Fixed `providers/base.py`, `gemini_provider.py`, `groq_provider.py`, and `provider_doctor.py --probe` to classify sanitized enums (`INVALID_CREDENTIALS`, `NETWORK_ERROR`, `BAD_REQUEST`, `QUOTA_EXHAUSTED`, `MODEL_UNAVAILABLE`) with zero key echoes.
- **Reliability & UX:** Added `app.state.active_workers` for real `RUNNING`-task Emergency Stop, `POST /api/conversations/{id}/rename`, Desktop UX upgrades (provider pill, `Last OK:`, Copy, Retry, Rename, auto-scroll preservation, attachment indicator), and extensible `AvatarRenderer` interface (`11/11` states, `desktop/src/components/avatar/`).
- **Verification & Metrics:** **`69/69` pytest PASS**, build **`2.53 s`**, **`18/18` real Electron `45.8.3` E2E PASS** (controlled Unicode stream `218.78 / 804.57 ms`, `24.95 ms` cancel, `RUNNING` worker halted, Offline PC zero sandbox markers, **`370.89 MB` RSS**, **`913.74 ms` warm startup**, **`127.48 ms` shutdown**).
- **Next Step:** Phase 06B-4 (`docs/NEXT_PHASE.md`).

## 2027-01-01 — Night Agent (Laptop) — Phase 06B-4 (`v0.7.0` Original Procedural 3D J.A.R.V.I.S 08 Robot)
- **Original 3D Robot (`three@0.188.0`, 0 runtime deps):** Built modular articulated procedural robot (`desktop/src/components/avatar/robot/` — **`97` meshes, `77` geometries**, white ceramic shell, dark glossy visor, expressive cyan eyes/eyelids/brows/mouth, dual antennas, ribbed neck, chest energy core, articulated arms/hands/legs, oversized boots planted at `y = 0.000`). Lazy-loaded chunk (`152.03 kB` gz).
- **14-State Engine & Desktop Redesign:** Built `AvatarStateController`, `AvatarPerformanceManager`, `RobotAnimationController`, upgraded `AvatarHost` with ErrorBoundary + WebGL context-loss fallback, 6 layouts (`hud`, `focus`, `cockpit`, `minimal`, `conversation`, `companion`), and upgraded frameless mini-robot companion (`hud.html` with quick command bar, bounds clamping, click-through recovery, edge dock).
- **Visual QA Loop (2 Rounds):** Captured & inspected all **16/16** screenshots (`docs/DESKTOP_SCREENSHOTS/`, gitignored); caught & fixed 4 real bugs (Low-Resource `ResizeObserver` black canvas, duplicate caption pill, companion antenna headroom, narrow-window pill clipping) + raised eyebrows.
- **Verification & Metrics:** **`69/69` pytest PASS** (`52.89 s`, single clean run), **`13/13` Electron `45.8.3` 3D E2E PASS**, build **`3.40 s`**, cold start **`889.64 ms`**, warm start **`916.67 ms`**, 3D RSS **`447.28 MB`**, `3×` switch delta **`-15.41 MB`**, **`npm audit`: `0`**.
- **Next Step:** Cloud free-tier key + RAJ PC cutover (`docs/NEXT_PHASE.md`).

## 2027-01-01 — Night Agent (Laptop) — Phase 06B-5 (`v0.7.1` DPAPI Provider Vault, Truthful Status & Companion Closure)
- **Windows DPAPI Provider Vault:** Built `providers/secret_store.py` (`win32crypt` encrypted at rest, zero plaintext keys), 6 authenticated REST routes in `core/api.py`, allowlisted in `main.cjs`, and `ProviderSettingsSection.tsx` inside Settings.
- **Truthful Semantic Status & Provenance:** Eliminated false `VERIFIED OK` on chat/document replies (`RESPONSE_READY`, `DOCUMENT_ANSWER_READY`, `PROVIDER_UNAVAILABLE`, `VERIFIED_COMPLETE` strictly verifier-only). Added `source_kind` (`live_cloud` vs `qa_fixture` vs `mocked`) so fixtures never count as `live_ready_count`.
- **Capabilities, SOUL & Companion Closure:** Added `GET /api/capabilities/dashboard` (12 honest areas) + UI; widened Hinglish patterns in `core/intent_router.py`; verified companion mute/unmute, quick command → main chat, always-on-top, edge dock, click-through recovery, and hide. Caught & fixed minor `Copy` button wrap in `ChatPanel.tsx`.
- **Verification:** **`72/72` pytest PASS** (`46.49 s`), **`18/18` `e2e_electron_runner.py` PASS**, **`13/13` `e2e_v070_3d_runner.py` PASS**, **`npm audit`: `0`**. Live Cloud AI `LIVE_API` honestly **`BLOCKED`**.
- **Next Step:** Live free-tier cloud smoke test + RAJ PC cutover (`docs/NEXT_PHASE.md`).


## 2027-01-01 — Night Agent (Laptop) — Phase 06B-6 (`v0.7.2` Strict Free-Tier Policy, Trusted Verifier, OS Companion Proof & Soak)
- **Strict Free-Tier & Budgets (`providers/free_tier_policy.py`):** Flipped `BaseCloudProvider.__init__` default to `free_tier=False`; `unknown` fails closed (`PRICING_UNVERIFIED`), `paid` blocked (`PAID_USAGE_DISABLED`), model change resets eligibility to `unknown`, `UsageBudgetGuard` (`20 req / 16k tok`) enforced on generate/stream/test-generation.
- **Trusted Verifier Registry (`core/verification_policy.py`):** Explicit `TRUSTED_VERIFIERS` allowlist checking `state=completed`, `passed=True`, `task_id`, `device_id`, and non-stale `verified_at >= created_at`; read-only `is_last_task_status` returns `RESPONSE_READY`.
- **First-Run UX & OS Companion IPC:** Added `AI setup required` banner, `Model Eligibility` selector, budget readout, `jarvis:pet:inspect`, `jarvis:window:action` (`minimize`/`restore`), and explicit `{x, y}` bounds positioning.
- **Natural Hinglish Routing:** Added natural `"Mera naam <X> hai."`, `"Isko short mein batao."`, and `"PC online hai kya?"` patterns in `core/intent_router.py` + verified cross-actor store isolation.
- **Verification & Metrics:** **`75/75` pytest PASS** (`42.94 s`), **`14/14` `e2e_soak_stability.py` PASS** (`100` local chats in `1.65 s`, `0.0%` idle root CPU, `35 FPS`, `0` remaining children, `401.11 MB` baseline → `560.75 MB` peak on `30×` rapid `3D ↔ 2D` remounts → `523.14 MB` settled; GPU process `+127.95 MB` climb tracked for Phase 06B-7), **`13/13` `e2e_v070_3d_runner.py` PASS**, **`18/18` `e2e_electron_runner.py` PASS**, **`npm audit`: `0`**. Live Cloud AI `LIVE_API` honestly **`BLOCKED`**.
- **Next Step:** Phase 06B-7 visual upgrade, GPU context reuse & live cloud smoke (`docs/NEXT_PHASE.md`).


## 2027-01-01 — Night Agent (Laptop) — Phase 06B-7 (`v0.8.0` Live OpenRouter, Free-Model Router, Refined 3D Robot & GPU Fix)
- **Live OpenRouter Verified (`windows_dpapi` vault preserved untouched):** `openrouter_cloud` (`priority: 1`, `liquid/lfm-3-1.7b:free`, `verified_free`, `paid_usage_enabled: false`) passed real Electron streaming (`14+28=42`, `TTFT 1737 ms`; Python list/tuple `TTFT 1819 ms`) and non-stream `test-generation` (`760.54 ms`, `OK`).
- **Reliability & Root Causes:** Proved `EMPTY_RESPONSE` came from reasoning tokens exhausting `max_tokens=16` (`finish_reason=length`, `content=None`); bumped `test-generation` to `max_tokens=192`, added content-block list extraction, inline SSE errors, `Retry-After` cooldown, `create_app()` `secret_store` sharing, `attempted_error` preservation, and fixed `short mein` routing in `core/intent_router.py`.
- **Zero-Cost Free-Model Router (`providers/free_model_router.py`):** Added `GET /api/providers/free-models` (strictly `0/0` pricing + text output), ran bounded 3-model live probe (`nemotron-3.5-lightning` & `flint-v1.1` empty at `160` tokens, `glm-5.3` HTTP `429`), kept `liquid/lfm-3-1.7b:free` anchored as default.
- **Refined 3D Robot & GPU Fix:** Upgraded proportions (`108` meshes / `85` geos, larger head & eyes with dual specular highlights, compact torso, shorter legs grounded at `y=0`, 4-finger hands, dual-ring chest core, instant `Close-Up` zoom snap) + persistent WebGL canvas reuse (`contextCount === 1`, `forceContextLoss()` on real unmount) dropping `30×` switch GPU climb from `+127.95 MB → +9.10 MB` and peak RSS from `560.75 → 436.27 MB`.
- **Restored HUD Overview (`HudOverviewPanel.tsx`):** Live IST clock, `Weather UNCONFIGURED`, real `C:\`/`D:\` disk & RAM/CPU telemetry, Device Mesh, Scheduler, Voice `ON HOLD`, Camera `OFF (LOCKED)`, Discover Free Models, and auto-enabling `Cloud AI` once on initial load when `verified_free` provider exists.
- **Verification:** **`77/77` pytest PASS**, **`8/8` `e2e_v080_live_and_visual.py` PASS**, **`14/14` `e2e_soak_stability.py` PASS** (`39 FPS`, `100` chats in `1.51 s`, `0` child leaks), **`13/13` `e2e_v070_3d_runner.py` PASS** (`rss_switch_delta_mb: 3.39 MB`), **`18/18` `e2e_electron_runner.py` PASS**.
- **Next Step:** Higher-budget free-model Hinglish quality benchmark + RAJ PC cutover (`docs/NEXT_PHASE.md`).


## 2027-01-01 — Night Agent (Laptop) — Phase 07 (`v0.9.0` Cloud Privacy, 12-Req Free Benchmark, Multi-Model Router & Safe Markdown Chat)
- **Cloud Privacy Fix (`core/cloud_privacy.py`):** Removed silent auto-enable in `App.tsx`; default is now **`local_only`**, with **`cloud_chat`** (default `include_safe_history=False`) and **`private_session`** (local unless single-shot approved, always `contains_private_context=True`). Added secret/OTP/password/Aadhaar egress block before network calls across both `/api/chat` and `/api/chat/stream`.
- **12/12 Bounded Live Zero-Cost Benchmark (`docs/AI_MODEL_SCORECARD.md`):** Preserved working OpenRouter vault default **`liquid/lfm-3-1.7b:free`** (`68/100`, P1 `2476.6 ms`, `cost=0`). Proved **`nvidia/nemotron-3.5-lightning:free`** with `reasoning: {enabled: false}` achieves **`863.1 ms` P1** & **`1929.6 ms` valid JSON P2** (`87/100`, `cost=0`). Caught HTTP `400` on `stream=true + reasoning:false` (REQ 11–12) and fixed `openrouter_provider.py` to emit `reasoning:false` on `not stream` only (live re-verify deferred to respect `12/12` cap).
- **Multi-Model Router & Upgraded SOUL:** Added `ModelCapabilityRegistry`, 12-category `providers/intelligent_router.py`, `GET /api/models/registry`, and natural Roman Hinglish `config/SOUL.md` (zero repeated greetings / `"Sir"` spam / invented translations).
- **Safe Markdown Chat & Model Intelligence HUD:** Added zero-dependency XSS-proof `SafeMarkdown.tsx` (tables, syntax-highlighted code, `Copy Code`, blocked `javascript:` links, escaped `<script>`), `You / Edit`, expandable `Details`, `Regen`, amber **`PRIVATE SESSION • LOCAL`** 3D robot state, and HUD **Model Intelligence** card.
- **Verification & Consistent Soak:** **`79/79` pytest PASS**, **`5/5` non-live `e2e_v090` PASS** (`06` `NOT_RUN_BUDGET_CAP`), **`14/14` soak PASS** (`baseline 407.30` → `peak/end 477.83` → `post_settling 470.63 MB`, `30×` GPU flat `+11.56 MB`, **`58 FPS`**, `0` child leaks), **`13/13` 3D E2E PASS** (`rss_switch_delta_mb: 2.71 MB`), **`18/18` core Electron E2E PASS**.
- **Next Step:** Phase 08 cloud-first voice assistant architecture + streaming re-verify + RAJ PC cutover (`docs/NEXT_PHASE.md`).
