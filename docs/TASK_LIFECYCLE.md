# Task Lifecycle & Persistence (`core/task_journal.py`, `core/task_recovery.py`)

## Supported States (15 States)
- **Active / Pre-Execution:** `received`, `validating`, `planning`, `needs_user_input`, `awaiting_approval`, `waiting_for_device`, `ready`
- **Execution / Verification:** `running`, `verifying`, `unverified`
- **Terminal:** `completed`, `failed`, `blocked`, `cancelled`, `expired`

## Key Invariants
1. **Verifier-Only `COMPLETED`:** Transition to `completed` requires a non-null `VerificationEvidence(passed=True)` whose `verified_by` is NOT an LLM/agent self-certifier (`llm`, `assistant`, `agent`, `hermes`, `openclaw`, `self`).
2. **Idempotency:** Keyed by `(actor_ref, idempotency_key)` with canonical SHA-256 payload digest. Same payload → returns existing `task_id` (`duplicate=True`). Mutated payload → `IdempotencyConflictError` (`HTTP 409`).
3. **Atomic Queue Claim:** `claim_next_ready()` executes `BEGIN IMMEDIATE` so concurrent workers never double-claim the same task.
4. **Side-Effect Safety:** Side-effect tasks (`has_side_effect=True` or `is_read_only=False`) are forbidden from transitioning `running`/`verifying -> ready` automatically — state-machine enforced.
5. **Restart Recovery (`recover_after_restart()`):**
   - `completed` stays `completed`.
   - `cancelled` stays `cancelled`.
   - Expired waiting / queued / approval tasks → `expired`.
   - Interrupted **read-only** tasks within `max_attempts` → `ready`.
   - Interrupted **side-effect** tasks → `unverified` (never auto-repeated!).
6. **Audit Hygiene:** Raw user prompt text and secrets are NOT stored in `task_events`. Summaries pass through `redact_secrets()`.
