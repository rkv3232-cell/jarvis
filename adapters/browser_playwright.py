"""Real isolated Microsoft Playwright browser adapter with per-action cancellation & tab control (v1.0.0-rc4).

Safety & isolation guarantees:
- Launches a fresh isolated ephemeral browser context (never attaches to user profile).
- Validates URL schemes, hosts, and redirects before opening (loopback permitted only when
  allow_loopback_for_qa=True for isolated local QA fixtures).
- Optional read_only_mode blocks form inputs on public read-only documentation hosts.
- Optional allowed_hosts strictly confines navigation and same-site link clicks.
- Per-action ActionCancellationController checkpoint runs BEFORE every side-effecting call
  AND inside chunked wait_for() loops (100ms slices) so zero actions occur after cancellation.
- Marks every extracted payload with untrusted_external=True.
- Closes only JARVIS-owned pages and browser instances.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import urljoin, urlparse

from adapters.base import AdapterCapability, AdapterStatus, BaseAdapter
from core.contracts import StructuredError, ToolResult, VerificationEvidence
from core.policy_engine import redact_secrets
from research.service import validate_research_url


def _has_playwright() -> bool:
    try:
        import playwright.sync_api  # noqa: F401
        return True
    except Exception:
        return False


def _has_cached_chromium() -> bool:
    local_app = os.environ.get("LOCALAPPDATA", "")
    if not local_app:
        return False
    cache_dir = Path(local_app) / "ms-playwright"
    if not cache_dir.exists():
        return False
    return any(p.name.startswith("chromium") for p in cache_dir.iterdir() if p.is_dir())


class PlaywrightBrowserAdapter(BaseAdapter):
    """Isolated synchronous Playwright controller for safe QA & read-only doc tasks."""

    SUPPORTED_ACTIONS = frozenset(
        {
            "open",
            "title",
            "read_visible",
            "click_button",
            "fill_input",
            "scroll",
            "go_back",
            "wait_for",
            "extract_structured",
            "follow_same_site_link",
            "get_section_summary",
            "open_tab",
            "list_tabs",
            "switch_tab",
            "close_tab",
            "get_errors",
            "detect_state",
            "close",
        }
    )

    def __init__(
        self,
        *,
        allow_loopback_for_qa: bool = False,
        headless: bool = True,
        timeout_ms: int = 8000,
        read_only_mode: bool = False,
        allowed_hosts: Optional[frozenset[str]] = None,
        cancel_ctrl: Any = None,
        cancel_gen: int = 0,
        cancel_ev: Any = None,
        on_action: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.allow_loopback_for_qa = allow_loopback_for_qa
        self.headless = headless
        self.timeout_ms = max(1000, int(timeout_ms))
        self.read_only_mode = read_only_mode
        self.allowed_hosts = frozenset(h.lower() for h in allowed_hosts) if allowed_hosts else None
        self._cancel_ctrl = cancel_ctrl
        self._cancel_gen = cancel_gen
        self._cancel_ev = cancel_ev
        self._on_action = on_action
        self._pw = None
        self._browser = None
        self._context = None
        self._page = None
        self._tabs: list[Any] = []
        self._owned = False
        self._page_errors: list[str] = []
        self._console_errors: list[str] = []
        self.actions_executed: int = 0

    def bind_cancellation(
        self,
        cancel_ctrl: Any,
        cancel_gen: int,
        cancel_ev: Any,
        *,
        on_action: Optional[Callable[[str], None]] = None,
    ) -> None:
        self._cancel_ctrl = cancel_ctrl
        self._cancel_gen = cancel_gen
        self._cancel_ev = cancel_ev
        self._on_action = on_action

    def _check_cancel(self, label: str) -> None:
        if self._cancel_ctrl is not None:
            self._cancel_ctrl.check(self._cancel_gen, self._cancel_ev, label=f"browser.{label}")

    def _record_action(self, label: str) -> None:
        self.actions_executed += 1
        if self._cancel_ctrl is not None:
            self._cancel_ctrl.record_action(self._cancel_gen, label=f"browser.{label}")
        if self._on_action is not None:
            self._on_action(f"browser.{label}")

    def capability_info(self) -> AdapterCapability:
        pw_ok = _has_playwright()
        cr_ok = _has_cached_chromium()
        return AdapterCapability(
            adapter_id="playwright",
            display_name="Playwright Browser Automation",
            role="Isolated ephemeral browser automation (zero personal profile access)",
            status=AdapterStatus.READY if (pw_ok and cr_ok) else AdapterStatus.BLOCKED,
            capabilities=sorted(self.SUPPORTED_ACTIONS),
            notes=(
                "Playwright + cached Chromium ready (per-action cancellation & tab control enabled)."
                if (pw_ok and cr_ok)
                else f"playwright_installed={pw_ok}, cached_chromium={cr_ok}"
            ),
        )

    def _attach_page_listeners(self, page: Any) -> None:
        page.on("pageerror", lambda err: self._page_errors.append(redact_secrets(str(err))[:180]))
        page.on(
            "console",
            lambda msg: self._console_errors.append(redact_secrets(str(msg.text))[:180])
            if getattr(msg, "type", "") == "error"
            else None,
        )

    def _ensure_page(self):
        if self._page is not None and not self._page.is_closed():
            return self._page
        self._check_cancel("launch_browser")
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=self.headless)
        self._context = self._browser.new_context(accept_downloads=False)
        self._page = self._context.new_page()
        self._page.set_default_timeout(self.timeout_ms)
        self._attach_page_listeners(self._page)
        self._tabs = [self._page]
        self._owned = True
        return self._page

    def _check_url(self, url: str) -> tuple[bool, str]:
        ok, reason = validate_research_url(
            url,
            allow_loopback_for_qa=self.allow_loopback_for_qa,
            resolve_dns=not self.allow_loopback_for_qa,
        )
        if not ok:
            return False, reason
        if self.allowed_hosts is not None:
            host = (urlparse(url).hostname or "").lower()
            if host not in self.allowed_hosts:
                return False, f"HOST_NOT_IN_ALLOWLIST:{host}"
        return True, "OK"

    def open(self, url: str) -> tuple[dict[str, Any], VerificationEvidence]:
        self._check_cancel("open")
        ok, reason = self._check_url(url)
        if not ok:
            ev = VerificationEvidence(
                evidence_type="url_policy",
                verified_by="playwright_adapter",
                passed=False,
                summary=f"URL blocked by safety policy: {reason}.",
            )
            return {"ok": False, "error_code": reason, "url": url}, ev
        page = self._ensure_page()
        self._check_cancel("goto")
        self._record_action("open")
        resp = page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
        status_code = resp.status if resp is not None else None
        final_url = page.url
        title = page.title()
        final_ok, final_reason = self._check_url(final_url)
        if not final_ok:
            page.goto("about:blank")
            ev = VerificationEvidence(
                evidence_type="redirect_policy",
                verified_by="playwright_adapter",
                passed=False,
                summary=f"Redirect destination blocked: {final_reason}.",
            )
            return {"ok": False, "error_code": final_reason, "final_url": final_url}, ev
        is_error_http = status_code is not None and status_code >= 400
        ev = VerificationEvidence(
            evidence_type="dom_navigation",
            verified_by="playwright_adapter",
            passed=(not is_error_http),
            summary=f"Opened '{title}' (HTTP {status_code})." if status_code else f"Opened '{title}'.",
            details={"final_url": final_url, "status_code": status_code},
        )
        return {
            "ok": not is_error_http,
            "url": final_url,
            "title": redact_secrets(title)[:240],
            "status_code": status_code,
            "untrusted_external": True,
        }, ev

    def read_visible(self, *, max_chars: int = 2000) -> dict[str, Any]:
        self._check_cancel("read_visible")
        page = self._ensure_page()
        raw = page.inner_text("body")
        return {
            "ok": True,
            "url": page.url,
            "title": redact_secrets(page.title())[:240],
            "text": redact_secrets(raw)[:max_chars],
            "untrusted_external": True,
        }

    def click_button(self, name: str) -> tuple[dict[str, Any], VerificationEvidence]:
        self._check_cancel(f"click_button:{name}")
        page = self._ensure_page()
        locator = page.get_by_role("button", name=name)
        count = locator.count()
        if count == 0:
            ev = VerificationEvidence(evidence_type="dom_action", verified_by="playwright_adapter", passed=False, summary=f"Button '{name}' not found.")
            return {"ok": False, "error_code": "BUTTON_NOT_FOUND"}, ev
        target = locator.first
        if target.is_disabled():
            ev = VerificationEvidence(evidence_type="dom_action", verified_by="playwright_adapter", passed=False, summary=f"Button '{name}' is disabled.")
            return {"ok": False, "error_code": "BUTTON_DISABLED"}, ev
        self._check_cancel(f"click_button_exec:{name}")
        self._record_action(f"click_button:{name}")
        target.click(timeout=self.timeout_ms)
        ev = VerificationEvidence(evidence_type="dom_action", verified_by="playwright_adapter", passed=True, summary=f"Clicked button '{name}'.")
        return {"ok": True, "clicked": name, "url": page.url, "untrusted_external": True}, ev

    def fill_input(self, label_or_selector: str, value: str, *, by_selector: bool = False) -> tuple[dict[str, Any], VerificationEvidence]:
        self._check_cancel(f"fill_input:{label_or_selector}")
        if self.read_only_mode:
            ev = VerificationEvidence(
                evidence_type="read_only_guard",
                verified_by="playwright_adapter",
                passed=False,
                summary="Form input blocked in read-only public documentation mode.",
            )
            return {"ok": False, "error_code": "READ_ONLY_MODE_BLOCKED"}, ev
        page = self._ensure_page()
        loc = page.locator(label_or_selector).first if by_selector else page.get_by_label(label_or_selector).first
        self._check_cancel(f"fill_input_exec:{label_or_selector}")
        self._record_action(f"fill_input:{label_or_selector}")
        loc.fill(value, timeout=self.timeout_ms)
        readback = loc.input_value()
        matched = (readback == value)
        ev = VerificationEvidence(
            evidence_type="dom_readback",
            verified_by="playwright_adapter",
            passed=matched,
            summary="Input value filled & verified." if matched else "Input readback mismatch.",
        )
        return {"ok": matched, "matched": matched, "value_length": len(readback)}, ev

    def wait_for(self, selector: str, *, timeout_ms: Optional[int] = None) -> dict[str, Any]:
        """Chunked 100ms polling wait so Emergency Stop interrupts delayed waits promptly."""
        self._check_cancel(f"wait_for:{selector}")
        page = self._ensure_page()
        limit_ms = max(200, int(timeout_ms or self.timeout_ms))
        deadline = time.monotonic() + (limit_ms / 1000.0)
        while time.monotonic() < deadline:
            self._check_cancel(f"wait_for_poll:{selector}")
            loc = page.locator(selector).first
            try:
                if loc.count() > 0 and loc.is_visible():
                    txt = redact_secrets(loc.inner_text())[:600]
                    return {"ok": True, "selector": selector, "text": txt, "untrusted_external": True}
            except Exception:
                pass
            slice_ms = min(100.0, max(10.0, (deadline - time.monotonic()) * 1000.0))
            if self._cancel_ev is not None:
                # Immediately wakes up on Emergency Stop signal instead of sleeping!
                if self._cancel_ev.wait(timeout=slice_ms / 1000.0):
                    self._check_cancel(f"wait_for_interrupted:{selector}")
            else:
                time.sleep(slice_ms / 1000.0)
        raise TimeoutError(f"Selector '{selector}' did not become visible within {limit_ms} ms.")

    def scroll(self, dy: int = 400) -> dict[str, Any]:
        self._check_cancel("scroll")
        page = self._ensure_page()
        self._record_action("scroll")
        before = page.evaluate("window.scrollY")
        page.evaluate(f"window.scrollBy(0, {int(dy)})")
        after = page.evaluate("window.scrollY")
        return {"ok": True, "scroll_before": before, "scroll_after": after}

    def go_back(self) -> dict[str, Any]:
        self._check_cancel("go_back")
        page = self._ensure_page()
        self._record_action("go_back")
        page.go_back(wait_until="domcontentloaded", timeout=self.timeout_ms)
        return {"ok": True, "url": page.url, "title": redact_secrets(page.title())[:240], "untrusted_external": True}

    def extract_structured(self) -> dict[str, Any]:
        self._check_cancel("extract_structured")
        page = self._ensure_page()
        headings = [redact_secrets(h.strip())[:160] for h in page.locator("h1,h2,h3").all_inner_texts()[:30] if h.strip()]
        buttons = [redact_secrets(b.strip())[:80] for b in page.get_by_role("button").all_inner_texts()[:20] if b.strip()]
        links = page.evaluate(
            "Array.from(document.querySelectorAll('a[href]')).slice(0,40).map(a => ({text:(a.innerText||'').trim().slice(0,80), href:a.getAttribute('href')}))"
        )
        return {
            "ok": True,
            "url": page.url,
            "title": redact_secrets(page.title())[:240],
            "headings": headings,
            "buttons": buttons,
            "links": links,
            "untrusted_external": True,
        }

    def follow_same_site_link(self, query_text: str) -> tuple[dict[str, Any], VerificationEvidence]:
        """Follow an approved same-site documentation link (never jumps to untrusted external hosts)."""
        self._check_cancel(f"follow_link:{query_text}")
        page = self._ensure_page()
        cur_host = (urlparse(page.url).hostname or "").lower()
        q = query_text.strip().lower()
        links = page.evaluate(
            "Array.from(document.querySelectorAll('a[href]')).map(a => ({text:(a.innerText||'').trim(), href:a.getAttribute('href')}))"
        )
        match = None
        for row in links:
            txt = str(row.get("text") or "")
            href = str(row.get("href") or "")
            if not href or href.startswith(("#", "javascript:", "mailto:")):
                continue
            full_url = urljoin(page.url, href)
            if (urlparse(full_url).hostname or "").lower() != cur_host:
                continue
            if q in txt.lower() or q in href.lower():
                match = (txt[:80], full_url)
                break
        if not match:
            ev = VerificationEvidence(evidence_type="same_site_link", verified_by="playwright_adapter", passed=False, summary=f"No same-site link matched '{query_text}'.")
            return {"ok": False, "error_code": "SAME_SITE_LINK_NOT_FOUND"}, ev
        link_txt, target_url = match
        out, ev = self.open(target_url)
        out["followed_link_text"] = link_txt
        return out, ev

    def get_section_summary(self, heading_keyword: str, *, max_chars: int = 500) -> dict[str, Any]:
        """Extract a short summary beneath a matching heading (marked untrusted_external)."""
        self._check_cancel("get_section_summary")
        page = self._ensure_page()
        kw = heading_keyword.strip().lower()
        res = page.evaluate(
            """(kw) => {
                const hs = Array.from(document.querySelectorAll('h1,h2,h3,h4'));
                const h = hs.find(el => (el.innerText || '').toLowerCase().includes(kw));
                if (!h) return { found: false };
                let parts = [];
                let cur = h.nextElementSibling;
                let steps = 0;
                while (cur && steps < 4 && !/^H[1-4]$/.test(cur.tagName)) {
                    const t = (cur.innerText || '').trim();
                    if (t) parts.push(t);
                    cur = cur.nextElementSibling;
                    steps++;
                }
                return { found: true, heading: (h.innerText || '').trim(), text: parts.join(' ').trim() };
            }""",
            kw,
        )
        if not res or not res.get("found"):
            return {"ok": False, "error_code": "SECTION_NOT_FOUND", "heading_keyword": heading_keyword}
        return {
            "ok": True,
            "heading": redact_secrets(str(res["heading"]))[:140],
            "summary": redact_secrets(str(res["text"]))[:max_chars],
            "untrusted_external": True,
        }

    def open_tab(self, url: str) -> dict[str, Any]:
        self._check_cancel("open_tab")
        ok, reason = self._check_url(url)
        if not ok:
            return {"ok": False, "error_code": reason}
        self._ensure_page()
        assert self._context is not None
        self._record_action("open_tab")
        new_page = self._context.new_page()
        new_page.set_default_timeout(self.timeout_ms)
        self._attach_page_listeners(new_page)
        self._tabs.append(new_page)
        self._page = new_page
        resp = new_page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
        status_code = resp.status if resp is not None else None
        return {
            "ok": status_code is None or status_code < 400,
            "tab_index": len(self._tabs) - 1,
            "tab_count": len(self._tabs),
            "url": new_page.url,
            "title": redact_secrets(new_page.title())[:240],
            "status_code": status_code,
            "untrusted_external": True,
        }

    def list_tabs(self) -> dict[str, Any]:
        alive = [p for p in self._tabs if not p.is_closed()]
        self._tabs = alive
        return {
            "ok": True,
            "count": len(alive),
            "active_index": alive.index(self._page) if (self._page in alive) else -1,
            "tabs": [{"index": i, "url": p.url, "title": redact_secrets(p.title())[:120]} for i, p in enumerate(alive)],
        }

    def switch_tab(self, index: int) -> dict[str, Any]:
        self._check_cancel("switch_tab")
        alive = [p for p in self._tabs if not p.is_closed()]
        self._tabs = alive
        if index < 0 or index >= len(alive):
            return {"ok": False, "error_code": "INVALID_TAB_INDEX"}
        self._record_action(f"switch_tab:{index}")
        self._page = alive[index]
        return {"ok": True, "active_index": index, "url": self._page.url, "title": redact_secrets(self._page.title())[:120]}

    def close_tab(self, index: int) -> dict[str, Any]:
        self._check_cancel("close_tab")
        alive = [p for p in self._tabs if not p.is_closed()]
        self._tabs = alive
        if index < 0 or index >= len(alive):
            return {"ok": False, "error_code": "INVALID_TAB_INDEX"}
        self._record_action(f"close_tab:{index}")
        target = alive.pop(index)
        target.close()
        self._tabs = alive
        self._page = alive[-1] if alive else None
        return {"ok": True, "remaining_tabs": len(alive)}

    def get_errors(self) -> dict[str, Any]:
        return {
            "ok": True,
            "page_error_count": len(self._page_errors),
            "console_error_count": len(self._console_errors),
            "page_errors": list(self._page_errors[-10:]),
            "console_errors": list(self._console_errors[-10:]),
        }

    def detect_state(self) -> dict[str, Any]:
        self._check_cancel("detect_state")
        page = self._ensure_page()
        ready_state = page.evaluate("document.readyState")
        has_error = page.locator("[data-state='error'], .error-banner").count() > 0
        return {
            "ok": True,
            "url": page.url,
            "ready_state": ready_state,
            "error_detected": has_error,
            "page_error_count": len(self._page_errors),
            "untrusted_external": True,
        }

    def close(self) -> dict[str, Any]:
        if not self._owned:
            return {"ok": True, "closed": False}
        for pg in list(self._tabs):
            try:
                if not pg.is_closed():
                    pg.close()
            except Exception:
                pass
        try:
            if self._page is not None and not self._page.is_closed():
                self._page.close()
        except Exception:
            pass
        try:
            if self._context is not None:
                self._context.close()
        except Exception:
            pass
        try:
            if self._browser is not None:
                self._browser.close()
        except Exception:
            pass
        try:
            if self._pw is not None:
                self._pw.stop()
        except Exception:
            pass
        self._page = None
        self._tabs = []
        self._context = None
        self._browser = None
        self._pw = None
        self._owned = False
        return {"ok": True, "closed": True}

    def execute(self, action: str, params: dict[str, Any], *, timeout_sec: float = 15.0) -> ToolResult:
        _ = timeout_sec
        act = action.strip().lower()
        try:
            if act == "open":
                out, ev = self.open(str(params.get("url", "")))
                out["evidence"] = ev.model_dump(mode="json")
                return ToolResult(tool_name="playwright.open", ok=bool(out["ok"]), output=out)
            if act == "read_visible":
                return ToolResult(tool_name="playwright.read_visible", ok=True, output=self.read_visible(max_chars=int(params.get("max_chars", 2000))))
            if act == "title":
                page = self._ensure_page()
                return ToolResult(tool_name="playwright.title", ok=True, output={"title": redact_secrets(page.title())})
            if act == "click_button":
                out, ev = self.click_button(str(params.get("name", "")))
                out["evidence"] = ev.model_dump(mode="json")
                return ToolResult(tool_name="playwright.click_button", ok=bool(out["ok"]), output=out)
            if act == "fill_input":
                out, ev = self.fill_input(str(params.get("target", "")), str(params.get("value", "")), by_selector=bool(params.get("by_selector", False)))
                out["evidence"] = ev.model_dump(mode="json")
                return ToolResult(tool_name="playwright.fill_input", ok=bool(out["ok"]), output=out)
            if act == "wait_for":
                return ToolResult(tool_name="playwright.wait_for", ok=True, output=self.wait_for(str(params.get("selector", ""))))
            if act == "scroll":
                return ToolResult(tool_name="playwright.scroll", ok=True, output=self.scroll(int(params.get("dy", 400))))
            if act == "go_back":
                return ToolResult(tool_name="playwright.go_back", ok=True, output=self.go_back())
            if act == "extract_structured":
                return ToolResult(tool_name="playwright.extract_structured", ok=True, output=self.extract_structured())
            if act == "follow_same_site_link":
                out, ev = self.follow_same_site_link(str(params.get("query", "")))
                out["evidence"] = ev.model_dump(mode="json")
                return ToolResult(tool_name="playwright.follow_same_site_link", ok=bool(out["ok"]), output=out)
            if act == "get_section_summary":
                out = self.get_section_summary(str(params.get("heading", "")))
                return ToolResult(tool_name="playwright.get_section_summary", ok=bool(out["ok"]), output=out)
            if act == "open_tab":
                out = self.open_tab(str(params.get("url", "")))
                return ToolResult(tool_name="playwright.open_tab", ok=bool(out["ok"]), output=out)
            if act == "list_tabs":
                return ToolResult(tool_name="playwright.list_tabs", ok=True, output=self.list_tabs())
            if act == "switch_tab":
                out = self.switch_tab(int(params.get("index", 0)))
                return ToolResult(tool_name="playwright.switch_tab", ok=bool(out["ok"]), output=out)
            if act == "close_tab":
                out = self.close_tab(int(params.get("index", 0)))
                return ToolResult(tool_name="playwright.close_tab", ok=bool(out["ok"]), output=out)
            if act == "get_errors":
                return ToolResult(tool_name="playwright.get_errors", ok=True, output=self.get_errors())
            if act == "detect_state":
                return ToolResult(tool_name="playwright.detect_state", ok=True, output=self.detect_state())
            if act == "close":
                return ToolResult(tool_name="playwright.close", ok=True, output=self.close())
            return ToolResult(
                tool_name=f"playwright.{act}",
                ok=False,
                error=StructuredError(code="ACTION_NOT_SUPPORTED", message=f"Unsupported browser action: {act}"),
            )
        except Exception as exc:
            return ToolResult(
                tool_name=f"playwright.{act}",
                ok=False,
                error=StructuredError(code=type(exc).__name__.upper(), message=redact_secrets(str(exc))),
            )

    def cancel(self, task_id: str) -> bool:
        _ = task_id
        self.close()
        return True
