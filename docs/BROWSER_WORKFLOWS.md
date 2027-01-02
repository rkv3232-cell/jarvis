# JARVIS v1.0.0-rc4 — Realistic Browser Workflows (`adapters/browser_playwright.py`)

## Isolation & Safety Rules
- Ephemeral isolated Playwright Chromium (`browser.new_context(accept_downloads=False)`) — **zero** access to owner's Chrome/Edge profiles, cookies, or saved credentials.
- `allowed_hosts` confines navigation and same-site link follows strictly to approved public documentation hosts.
- `read_only_mode=True` blocks `fill_input()` cleanly (`READ_ONLY_MODE_BLOCKED`) on public sites.
- Synthetic form submissions remain restricted strictly to local `127.0.0.1` `tests/fixtures/qa_site.html`.
- Every extracted page payload carries `untrusted_external: true`.

## New `v1.0.0-rc4` Capabilities
- Per-action `ActionCancellationController.check()` before every side-effecting call (`open`, `fill_input`, `click_button`, `wait_for`, `scroll`, `go_back`, `open_tab`, `switch_tab`, `close_tab`, `follow_same_site_link`).
- Chunked `wait_for()` (`100ms` slices waking immediately on `Event.wait()`) instead of blind multi-second sleeps.
- `open_tab`, `list_tabs`, `switch_tab`, `close_tab`, `follow_same_site_link`, `get_section_summary`, `get_errors` (`pageerror` + console error tracking).

## Verified Live Public Read-Only Workflow (`public_docs_browser`) — **`PASS` (`LIVE_E2E`)**
- **Site:** `https://docs.python.org/3/tutorial/index.html` (`allowed_hosts={"docs.python.org"}`, `read_only_mode=True`)
- **Result:** **`3106.04 ms`**, `passed=true`
  - Page title: `"The Python Tutorial — Python 3.15.3 documentation"`
  - Headings extracted: `5`
  - Form input blocked: `read_only_guard_verified=true`
  - Same-site link followed: `"3. An Informal Introduction to Python — Python 3.15.3 documentation"`
  - Section summary extracted (`untrusted_external=true`)
  - `go_back_ok=true` (returned to `tutorial/index.html`)
  - Tab lifecycle: opened `library/index.html` (`tab_count=2`), switched to tab `0`, closed tab `1` (`remaining=1`)
  - Errors: `page_error_count=0`, `console_error_count=0`
