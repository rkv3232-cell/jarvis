---
name: document-reader
description: Read-only content extraction and Q&A from explicitly selected TXT, MD, CSV, and supported document files.
permission_level: L1
allowed_tools:
  - file.read
  - file.qa
requires_approval: false
privacy_class: private_local_only
executable: false
---

## Purpose
Read actual content from an explicitly selected file and answer owner questions accurately using grounded passages (never filename metadata alone).

## Activation Conditions
- Owner supplies or selects a document with a question or summarization request.

## Required Inputs
- Explicit file path (validated against traversal and protected paths) and user question.

## Allowed Tools
- `file.read`
- `file.qa`

## Permission Level
- **L1** for local read-only Q&A; **L3** if uploading any document content to a cloud destination.

## Execution Procedure
1. Validate file exists, format is supported (start with TXT/MD/CSV), and size is within limits.
2. Reject path traversal and protected resources (e.g., Aadhaar UCL, `.env`).
3. Extract actual content and answer strictly from retrieved passages.
4. Keep explicit save/print workflows separate (require confirmation).

## Failure Handling
- Encrypted, scanned, oversized, or missing file -> give honest error message; never guess content.

## Verification Criteria
- Answer cites actual extracted text/line/passage; zero unintended save or print actions.

## Example Commands
- "Is notes.txt file mein kaunse 3 action items likhe hain?"

## Privacy Restrictions
- No silent cloud upload; redact detected sensitive patterns before displaying snippets.
