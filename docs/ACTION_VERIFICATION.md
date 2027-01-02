# JARVIS v1.0.0-rc4 — Independent Action Verification

## What Does **NOT** Count as Completion Proof
- HTTP `200`, model text saying "Done"/"Saved", process PID alone, blind click without post-action readback, or pixel diff mislabeled as visual understanding.

## Required Task-Specific Evidence (`ActionEvidenceRecord`)
- **`real_calculator` (`REAL_APP`, `LIVE_E2E PASS`):** `ApplicationFrameWindow` PID/HWND + real UIA `InvokePattern` presses (`8`/`9`/`8`/`1`) + live localized `CalculatorResults` readback (`'प्रदर्शन 10,992 है'` → `10992`, `500`, `250`, `0`) + focus-change abort + cancel `actions_after_cancel=0` + clean close. `deterministic_math_fallback_used: false`.
- **`real_notepad` (`REAL_APP`, `BLOCKED` on user tab):** Refuses to hijack restored user Notepad tabs (`EXISTING_NOTEPAD_SESSION_AMBIGUOUS`); when clean, requires `RichEditD2DPT` UIA readback + `#32770` Save As (`IDOK=1`) + disk SHA-256 + close + reopen UIA re-verification + clean close.
- **`public_docs_browser` (`REAL_PUBLIC_READONLY`, `LIVE_E2E PASS`):** Real `docs.python.org` HTTP status, `read_only_guard_verified=true`, title, headings, same-site link follow, section summary, `go_back_ok=true`, 2-tab lifecycle, `0` page/console errors.
- **`cancel_proof` (`QA_FIXTURE`, `LIVE_E2E PASS`):** Separate `signal_latency_ms`, `stop_latency_ms`, `cleanup_latency_ms`, and strict proof that `actions_after_cancel == 0`.
- **`workflow_d_v2` (`QA_FIXTURE`, `LIVE_E2E PASS`):** Earliest `Aadhaar UCL` block + one-shot frame + RAM crop (`120×80`) + `pixel_diff_only` (`78.62%`) + `accessibility_tree_metadata` + `CLOUD_VISION: BLOCKED` + frame discard.
- **`workflow_a`..`workflow_e` (`QA_FIXTURE`):** Retained honestly labeled as controlled QA fixtures (never reported as general third-party desktop mastery).
