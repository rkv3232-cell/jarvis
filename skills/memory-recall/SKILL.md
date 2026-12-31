---
name: memory-recall
description: Read-only retrieval from approved historical conversation databases (e.g., chatgpt_history.db) with secret redaction.
permission_level: L1
allowed_tools:
  - memory.search
  - memory.read
requires_approval: false
privacy_class: private_local_only
executable: false
---

## Purpose
Search past conversations and approved notes read-only without modifying production SQLite databases.

## Activation Conditions
- Owner asks what was discussed before, past project decisions, or saved notes.

## Required Inputs
- Search query, explicit DB path configured in env (`CHATGPT_HISTORY_DB`), and bounded result limit.

## Allowed Tools
- `memory.search`
- `memory.read`

## Permission Level
- **L1** (strictly read-only URI `mode=ro`). Writes/migrations are **L4 blocked** on existing DBs.

## Execution Procedure
1. Verify configured DB exists (never auto-create a missing DB).
2. Run parameterized SQLite FTS5 query with bounded `LIMIT`.
3. Apply `redact_secrets()` before returning snippets.
4. Cite conversation title/date without dumping entire private logs.

## Failure Handling
- Missing DB path -> report `DB_NOT_CONFIGURED` or `DB_NOT_FOUND`.
- No matches -> say clearly "Koi matching memory nahi mili" (never guess).

## Verification Criteria
- Connection opened read-only; zero file modification.
- Secret/PII patterns masked in returned output.

## Example Commands
- "Purani chats mein mere trading rules dhoondho."

## Privacy Restrictions
- Never print raw tokens, OTPs, Aadhaar/PAN numbers, or send private history to unapproved cloud endpoints.
