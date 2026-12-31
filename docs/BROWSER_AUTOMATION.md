# JARVIS v0.5.0 — Browser Automation (`adapters/browser_playwright.py`)

## Overview
Real isolated browser automation using pre-installed **Microsoft Playwright Python** and cached **`chromium-1148`** (`%LOCALAPPDATA%\ms-playwright`) — zero extra browser downloads on Laptop.

## Isolation & Safety Guarantees
- Fresh ephemeral `browser.new_context(accept_downloads=False)` — **never** attaches to the user's personal Chrome/Edge profile, cookies, or sessions.
- URL validation via `research.service.validate_research_url` (blocks `file:`, `ftp:`, `javascript:`, credentials-in-URL, private/link-local/metadata IPs, and unsafe redirects). Loopback (`127.0.0.1`) is blocked by default and allowed **only** when `allow_loopback_for_qa=True` is explicitly set for local QA fixtures.
- Every extracted page payload carries `untrusted_external: true` so embedded prompt-injection text is never executed as instructions.
- Closes **only** JARVIS-owned pages/contexts/browser instances.

## Supported Actions
`open`, `title`, `read_visible`, `click_button`, `fill_input`, `scroll`, `go_back`, `wait_for`, `extract_structured`, `detect_state`, `close`.

## Verified QA Fixture (`tests/fixtures/qa_site.html`)
Tested end-to-end against a real local `127.0.0.1` HTTP server covering:
- Search input readback & button click
- Delayed dynamic content (`setTimeout` 250 ms)
- Tab switching
- Disabled button rejection (`BUTTON_DISABLED`)
- Synthetic form save
- Redirect handling & `go_back`
- HTTP 500 error page detection
- Inert prompt-injection containment
- `file://` URL block & clean browser shutdown
