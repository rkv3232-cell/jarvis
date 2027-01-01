# J.A.R.V.I.S 08 — Desktop Chat Interface Design (`v0.9.0`)

## Secure Zero-Dependency Markdown Renderer (`desktop/src/components/chat/SafeMarkdown.tsx`)
- Pure React AST rendering — **ZERO `dangerouslySetInnerHTML`**, zero raw HTML execution, zero new npm dependencies, full CSP compliance.
- Supports **bold**, *italic*, `#/##/###` headings, bullet & numbered lists, **Markdown tables**, inline code pills, **fenced code blocks with syntax highlighting** (`kw`, `str`, `cm`, `num`) + **`Copy Code`**, unclosed streaming fences, and **safe links** (`https:`/`http:`/`mailto:` only; blocks `javascript:`/`data:`/`file:` with strikethrough indicator).

## Professional Chat UX (`desktop/src/components/panels/ChatPanel.tsx`)
- Clean **`You`** label on user messages (with **`Edit`** loader to draft without duplicating system actions).
- Compact source label on assistant messages (`Cloud • ...` / `Local Core` / `Document Q&A`) with **`Details`** (expandable provenance, provider, model, TTFT, buffered/stream, sent/excluded counts, routing reason), **`Regen`**, and **`Copy`**.
- Explicit **Privacy Mode** selector (`Local Only` default / `Cloud Chat` / `Private Session`) + live outbound egress bar + optional **`Safe history`** checkbox.
- Supports New, Rename, Switch, Search (`no-match` state), Attach (local Q&A), Stop, and Retry.
