# JARVIS v0.5.1 — Current Progress Checkpoint (Prompt 06A COMPLETE)

- **Version:** `v0.5.1` (Production Hardening)
- **Completed Prompt 06A Milestones:**
  - **SQLite Pool Cross-Thread Leak Fixed:** Rewrote `core/sqlite_pool.py` (thread-ID ownership, per-entry `RLock`, generation tracking, rollback before close, loud error collection, `is_closed`/`reopen()`). Original repro now raises `ProgrammingError` on old worker handle and `RuntimeError` on post-close `get()`; zero `WinError 32` cleanup leaks.
  - **Real External Windows UI Automation:** Added `adapters/windows_uia.py` controlling an EMPTY external Win32 `Edit` process via real COM `IUIAutomation` `ValuePattern` (zero self-writing target, cross-verified readback, cancel & focus-change guards). Old Tkinter flow relabeled `fixture_self_test`.
  - **Official MCP SDK `2.4.1` Interop Verified:** Isolated QA venv on `D:` ran official `mcp.ClientSession` against `mcp_server/server.py` (16 tools, `TaskJournal` correlation, error handling, clean shutdown).
  - **Honest Capability Audit:** Updated `core/skill_registry.py` + `GET /api/skills` (`local_ready_count` + `full_capability_ready_count`), wrote `docs/CAPABILITY_MATRIX.md`.
  - **Document Intelligence Upgraded:** Fixed ISO-date `_ARITH_RE` bug (`2026-12-31` no longer evaluates as `2014`), added heading/paragraph grouping, DOCX tables, XLSX row refs, JSON key sections, conflicting-date flagging, exact quotes, and multi-doc isolation.
  - **Historical Memory Compatibility:** All 5 backup DBs verified read-only (`?mode=ro`, `RO_WRITE_BLOCKED: True`, all 5 FTS5 tables present) with zero personal content read; added `config/memory_paths.example.yaml`.
  - **Cloud Provider Full `/api/chat` Path Fixed:** Wired `cloud_route` into `/api/chat` & `/api/chat/stream` + multi-turn history; created `scripts/configure_provider.py` (hidden `getpass`).
  - **Telegram Full 15-Command Mock Receiver Test:** Fixed hardcoded `v0.3.0` version string and honest `/skills` summary; verified all 15 commands + bot suffix + dup + unauth + unknown + `/stop`.
  - **Desktop Source Recovery:** Found complete React/Electron snapshots in `D:\Agent anti\build\backups\`; wrote `docs/DESKTOP_RECOVERY_REPORT.md`.
  - **RAJ PC Preflight:** Created `scripts/raj_pc_preflight.ps1` + `scripts/raj_pc_setup_launcher.ps1` (`DryRun` verified read-only).
