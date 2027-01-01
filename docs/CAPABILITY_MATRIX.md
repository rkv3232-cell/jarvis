# JARVIS v0.6.2 — Honest Capability Matrix (All 10 Skills)

> Verified directly against `core/skill_registry.py` and live/isolated execution. Never confuses metadata or handler presence with full external capability.

| # | Skill | Metadata | Handler | Local Verified | Ext. Dep Required | Ext. Dep Configured | `full_capability_ready` | Scope / Supported Operations | Missing Capabilities |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :--- |
| 1 | `system-doctor` | Yes | Yes | Yes | No | N/A | **Yes** | `telemetry_snapshot`, `routing_config_check`, `skill_registry_summary` | — |
| 2 | `safe-pc-ops` | Yes | Yes | Yes | No | Yes (Windows) | **Yes** (within allowlist) | Telemetry, `calc`, QA `notepad`, QA file SHA-256, `get_foreground_window_info`, **`run_external_qa_editor_flow` (real cross-process Win32 UIA)** | `volume_control`, `wallpaper_set`, `arbitrary_app_launch`, `unrestricted_gui_macro` |
| 3 | `quality-assurance` | Yes | Yes | Yes | No | N/A | **Yes** (local scope) | `config_presence_check`, `skill_frontmatter_check`, `windows_adapter_probe` | `remote_pc_live_e2e` |
| 4 | `memory-recall` | Yes | Yes | Yes | Optional | Env-dependent (`CHATGPT_HISTORY_DB`) | **Yes** (local FTS5) | `app_memory_fts5_search`, `historical_chatgpt_ro_search` | `historical_db_env_unconfigured` (when unset) |
| 5 | `document-reader` | Yes | Yes | Yes | No | N/A | **Yes** (keyword scope) | 7 formats (`TXT/MD/CSV/JSON/PDF/DOCX/XLSX`), headings, DOCX tables, XLSX row refs, conflict-date flag, exact quote, honest `found=False` | `scanned_pdf_ocr`, `cloud_semantic_qa` |
| 6 | `daily-briefing` | Yes | Yes | Yes | No | N/A | **Yes** (local scope) | `current_utc_timestamp`, live CPU/RAM, real SQLite reminders | `weather_api`, `news_feed`, `calendar_sync` |
| 7 | `research-brief` | Yes | Yes | Yes | **Yes** (`TAVILY_API_KEY`) | No (Laptop) | **No** | `rss_url_only`: public RSS/Atom fetch, approved URL extract, SSRF/XXE guards | `general_web_keyword_search` |
| 8 | `study-helper` | Yes | Yes | Yes | **Yes** (cloud LLM) | No (Laptop) | **No** | `static_predefined_plus_optional_cloud`: **3 predefined topics** (`om ka niyam`, `ohm`, `pythagoras`) | `general_syllabus_ai_tutor` |
| 9 | `raj-video-lab` | Yes | Yes | Yes | **Yes** (send/pricing) | No | **No** | `draft_only`: polite reply drafts with `[OWNER CONFIRM]` placeholders (never invents rates) | `approved_external_send_channel`, `pricing_sheet_binding` |
| 10 | `coding-assistant` | Yes | Yes | Yes | No | N/A | **Yes** (read-only limited) | **`git_status` ONLY** | `file_edit`, `git_diff`, `pytest_runner`, `cloud_code_review` |

**Honest Rollup (Laptop default env):** `10/10` metadata valid · `10/10` handlers bound · `10/10` local scope verified · **`7/10` `full_capability_ready`** (`research-brief`, `study-helper`, and `raj-video-lab` explicitly report missing external prerequisites).
