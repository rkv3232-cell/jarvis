# JARVIS v1.0.0-rc4 — Known Limitations & Honest Blockers

1. **Real Microsoft Notepad (`BLOCKED` on Laptop Today):** `real_notepad` safely returned `EXISTING_NOTEPAD_SESSION_AMBIGUOUS` because Windows 11 Notepad automatically restored an existing user document tab (`JARVIS_FULL_AUDIT_HINGLISH.txt`). Must re-run once user tabs are closed (or on a clean RAJ PC desktop) — never substituted with custom QA Editor!
2. **Cloud Vision Understanding = `BLOCKED`:** One-shot local capture, crop, pixel diff, and a11y metadata explanation are verified. OpenRouter catalog lists `google/gemma-4-31b-it:free` and `particle-ai/particle-1:free` as image-capable zero-cost models, but both previously returned HTTP `429 RATE_LIMITED`. Zero screenshots uploaded automatically.
3. **Physical RAJ PC Offline:** `raj_pc_preflight.ps1`, `raj_pc_setup_launcher.ps1`, and `raj_pc_discover_agents.ps1` are updated and dry-run verified on Laptop only (`PARSE_ERRORS=0`). Dual-machine pairing awaits physical RAJ PC.
4. **OpenSky / Open Skydive Absent on Laptop:** `TEMPLATE_ONLY_MISSING_CHECKOUT`; `UI-TARS-desktop` permanently rejected.
5. **Voice Gaps:** Native Hindi STT `NOT_RUN`, Windows Hindi SAPI voice pack unavailable (`HINDI_VOICE_UNAVAILABLE`), Sarvam `HTTP 402` respected, Groq chat LLM `model_eligibility: "unknown"`.
6. **Held / Disabled Features:** Wake-word `DISABLED_POLICY`, voice cloning `ON HOLD`, private camera `OFF`, continuous screen capture `OFF`, Telegram disabled, weather unconfigured, Gemini invalid.
7. **Screenshot Scroll Detail:** `v100rc4_02..04` show `VERIFIED COMPLETE` status on the 3D robot and `Retry Last` button, without auto-scrolling the evidence log below the fold (evidence JSON verified via DOM assertions inside `e2e_v100rc4_computer_ui.py`).
