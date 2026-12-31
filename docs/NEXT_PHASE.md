# Next Engineering Phase (Phase 6B — Live RAJ PC Deployment & Real Third-Party E2E)

## Completed in `v0.5.1` (Prompt 06A)
- Fixed confirmed cross-thread `SQLiteConnectionPool` leak (`still open after close_all: 1` → `ProgrammingError` / `RuntimeError` + zero `WinError 32`).
- Added real independent cross-process Windows UI Automation (`adapters/windows_uia.py`, COM `IUIAutomation` `ValuePattern`, zero self-writing target).
- Independently verified `mcp_server/server.py` against **official MCP Python SDK `2.4.1`** in isolated QA venv on `D:`.
- Audited all 10 skills honestly (`docs/CAPABILITY_MATRIX.md`, `local_ready_count=10`, `full_capability_ready_count=7`).
- Upgraded document intelligence (fixed ISO-date arithmetic bug, headings, DOCX tables, XLSX row refs, conflicting-date detection, multi-doc isolation).
- Verified all 5 backup DB schemas read-only (`RO_WRITE_BLOCKED: True`, all FTS5 present, zero personal data read) + `config/memory_paths.example.yaml`.
- Fixed `/api/chat` & `/api/chat/stream` cloud route wiring + added `scripts/configure_provider.py`.
- Verified all 15 Telegram commands via mock HTTP receiver + fixed stale `v0.3.0` string.
- Recovered desktop source snapshot inventory (`docs/DESKTOP_RECOVERY_REPORT.md`).
- Added `scripts/raj_pc_preflight.ps1` + `scripts/raj_pc_setup_launcher.ps1`.

## Next Steps on RAJ PC (Phase 6B)
1. Run `.\scripts\raj_pc_setup_launcher.ps1 -DryRun` on RAJ PC (`E:\raj verma\Raj Projects\Jarvis`).
2. Run **physical Laptop ↔ RAJ PC E2E** over private Tailscale/LAN TLS tunnel (`WS /ws/node`).
3. Execute bounded free-tier live cloud provider smoke test after configuring keys via `scripts/configure_provider.py`.
4. Connect real `hermes-agent` on RAJ PC to `python -m mcp_server.server` (keeping `PolicyEngine` & `TaskJournal` inside JARVIS).
5. Enable single live Telegram receiver only after confirming zero competing webhook/process.
6. Re-scaffold minimal `desktop/` Vite+Electron shell around recovered `pre-omega` / `pre-omnivision` React components mapped strictly to `v0.5.1` APIs.
