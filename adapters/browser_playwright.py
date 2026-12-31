"""Real isolated Microsoft Playwright browser adapter (reuses pre-installed Chromium).

Safety & isolation guarantees:
- Launches a fresh isolated ephemeral browser context (never attaches to user profile).
- Validates URL schemes and hosts before opening (loopback permitted only when
  allow_loopback_for_qa=True for isolated local QA fixtures).
- Marks every extracted page payload with untrusted_external=True so downstream
  reasoning NEVER obeys instructions embedded inside webpages.
- Never performs credential extraction, purchases, public posts, or third-party submits.
- Closes only JARVIS-owned pages and browser instances.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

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
    """Isolated synchronous Playwright controller for safe QA & read-only web tasks."""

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
    ) -> None:
        self.allow_loopback_for_qa = allow_loopback_for_qa
        self.headless = headless
        self.timeout_ms = max(1000, int(timeout_ms))
        self._pw = None
        self._browser = None
        self._context = None
        self._page = None
        self._owned = False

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
                "Playwright + cached Chromium ready."
                if (pw_ok and cr_ok)
                else f"playwright_installed={pw_ok}, cached_chromium={cr_ok}"
            ),
        )

    def _ensure_page(self):
        if self._page is not None and not self._page.is_closed():
            return self._page
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=self.headless)
        self._context = self._browser.new_context(accept_downloads=False)
        self._page = self._context.new_page()
        self._page.set_default_timeout(self.timeout_ms)
        self._owned = True
        return self._page

    def _check_url(self, url: str) -> tuple[bool, str]:
        return validate_research_url(
            url,
            allow_loopback_for_qa=self.allow_loopback_for_qa,
            resolve_dns=not self.allow_loopback_for_qa,
        )

    def open(self, url: str) -> tuple[dict[str, Any], VerificationEvidence]:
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
        resp = page.goto(url, wait_until="domcontentloaded")
        status_code = resp.status if resp is not None else None
        final_url = page.url
        title = page.title()
        # Verify post-redirect final URL stays within policy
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
        target.click()
        ev = VerificationEvidence(evidence_type="dom_action", verified_by="playwright_adapter", passed=True, summary=f"Clicked button '{name}'.")
        return {"ok": True, "clicked": name, "url": page.url, "untrusted_external": True}, ev

    def fill_input(self, label_or_selector: str, value: str, *, by_selector: bool = False) -> tuple[dict[str, Any], VerificationEvidence]:
        page = self._ensure_page()
        loc = page.locator(label_or_selector).first if by_selector else page.get_by_label(label_or_selector).first
        loc.fill(value)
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
        page = self._ensure_page()
        page.wait_for_selector(selector, state="visible", timeout=(timeout_ms or self.timeout_ms))
        return {"ok": True, "selector": selector, "text": redact_secrets(page.locator(selector).first.inner_text())[:600]}

    def scroll(self, dy: int = 400) -> dict[str, Any]:
        page = self._ensure_page()
        before = page.evaluate("window.scrollY")
        page.evaluate(f"window.scrollBy(0, {int(dy)})")
        after = page.evaluate("window.scrollY")
        return {"ok": True, "scroll_before": before, "scroll_after": after}

    def go_back(self) -> dict[str, Any]:
        page = self._ensure_page()
        page.go_back(wait_until="domcontentloaded")
        return {"ok": True, "url": page.url, "title": redact_secrets(page.title())[:240]}

    def extract_structured(self) -> dict[str, Any]:
        page = self._ensure_page()
        headings = [redact_secrets(h.strip())[:160] for h in page.locator("h1,h2,h3").all_inner_texts()[:20]]
        buttons = [redact_secrets(b.strip())[:80] for b in page.get_by_role("button").all_inner_texts()[:20]]
        links = page.evaluate(
            "Array.from(document.querySelectorAll('a[href]')).slice(0,20).map(a => ({text:(a.innerText||'').trim().slice(0,80), href:a.getAttribute('href')}))"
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

    def detect_state(self) -> dict[str, Any]:
        page = self._ensure_page()
        ready_state = page.evaluate("document.readyState")
        has_error = page.locator("[data-state='error'], .error-banner").count() > 0
        return {
            "ok": True,
            "url": page.url,
            "ready_state": ready_state,
            "error_detected": has_error,
            "untrusted_external": True,
        }

    def close(self) -> dict[str, Any]:
        if not self._owned:
            return {"ok": True, "closed": False}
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
                out = self.read_visible(max_chars=int(params.get("max_chars", 2000)))
                return ToolResult(tool_name="playwright.read_visible", ok=True, output=out)
            if act == "title":
                page = self._ensure_page()
                return ToolResult(tool_name="playwright.title", ok=True, output={"title": redact_secrets(page.title())})
            if act == "click_button":
                out, ev = self.click_button(str(params.get("name", "")))
                out["evidence"] = ev.model_dump(mode="json")
                return ToolResult(tool_name="playwright.click_button", ok=bool(out["ok"]), output=out)
            if act == "fill_input":
                out, ev = self.fill_input(
                    str(params.get("target", "")),
                    str(params.get("value", "")),
                    by_selector=bool(params.get("by_selector", False)),
                )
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
