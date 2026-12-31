# Architecture — J.A.R.V.I.S. PC-First v1.0

> Grounded in [JARVIS_PC_FIRST_PRD.md](JARVIS_PC_FIRST_PRD.md). Compatible ideas from `TRIO_ARCHITECTURE_PLAN.md` are retained behind replaceable adapter boundaries.

## Core Control Plane Flow
```text
Desktop HUD / Laptop / Owner-only Telegram / Push-to-Talk
                        |
          Channel Adapter + Identity Check
                        |
          RAJ PC — JARVIS Core (Authoritative)
                        |
     TaskController (idempotency + exact device target)
                        |
          PolicyEngine (L1 / L2 / L3 bound / L4 blocked)
                        |
     +------------------+------------------+
     |                  |                  |
ModelRouter         Memory Search     Adapters (Replaceable)
(Cloud-first)       (SQLite RO)       Hermes / OpenClaw / NOCA /
                                      Native Win / Playwright / MCP
     |                  |                  |
     +------------------+------------------+
                        |
       Independent Verifier (Proof Required)
                        |
          Completed | Unverified | Failed | Cancelled
```

## Implemented Foundation Modules (`core/` & `adapters/`)
- `core/contracts.py` — Shared typed Pydantic models (`IncomingCommand`, `UserIdentity`, `DeviceIdentity`, `IntentClassification`, `ExecutionPlan`, `ApprovalGrant`, `PermissionDecision`, `ToolResult`, `VerificationEvidence`, `TaskState`, `StructuredError`, `ProviderHealth`).
- `core/policy_engine.py` — Deterministic L1–L4 authorization gate + `redact_secrets()` + prompt-injection detector. Rejects bare `confirmed=True`, protects Aadhaar UCL and production DB writes, keeps camera `OFF` and voice cloning `ON HOLD`.
- `core/task_controller.py` — Single authoritative task state machine with SHA-256 payload idempotency, strict no-silent-fallback device targeting, immediate cancellation, and verifier-only `COMPLETED` gate (forbids LLM/agent self-certification).
- `core/model_router.py` — Cloud-first YAML config loader and health/cooldown router. Enforces `no_local_models: true`, `free_first: true`, `paid_usage_enabled: false` by default, rate-limit cooldown, and zero secret printing.
- `core/skill_loader.py` — `SKILL.md` frontmatter and required-section validator. Explicitly keeps `executable=False` until bound to a live verified runtime tool.
- `adapters/base.py` — Abstract adapter contract + `PlannedAdapter` honest placeholder refusing fake execution.

## Conflict-Free Rules
1. **One Telegram Receiver:** Never run two active bots/gateways with the same `TELEGRAM_BOT_TOKEN`.
2. **One Authoritative Task Controller:** Adapters propose/execute; only JARVIS Core approves policy and verifies completion.
3. **One Memory Source of Truth:** Existing SQLite DBs remain read-only from helper scripts until explicit migration backup + approval.
4. **Cloud-First, Zero Local AI Models (v1.0):** No Ollama, local LLM, local OCR, local embeddings, or local voice models downloaded/run.
5. **No Silent Cross-Device Fallback:** `PC` offline does not silently execute on `LAPTOP`.
