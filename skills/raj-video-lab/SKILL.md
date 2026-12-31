---
name: raj-video-lab
description: Client reply drafts, quotation drafts, and approved booking workflows for Raj Video Mixing Lab (no invented prices or phone numbers).
permission_level: L2
allowed_tools:
  - draft.create
  - memory.search
  - reminder.create
requires_approval: true
privacy_class: business_confidential
executable: false
---

## Purpose
Prepare polite, accurate Hindi/Hinglish client reply drafts, quotation layouts, and booking reminders for **Raj Video Mixing Lab** (Dullahapur, Ghazipur).

## Activation Conditions
- Owner asks to draft a wedding/event client reply, quotation outline, or booking reminder.
- Never triggered automatically by external messages without owner review.

## Required Inputs
- Event type/dates, client requirements, and owner-provided pricing/phone/confirmation details.

## Allowed Tools
- `draft.create` (drafts only)
- `memory.search` (read-only approved references)
- `reminder.create` (internal follow-up)

## Permission Level
- **L2** for drafting locally; **L3 (explicit bound approval)** before sending any message to a real client.

## Execution Procedure
1. Check supplied details for missing price, date, or phone fields.
2. Draft a polite, clear Hindi/Hinglish response (Bride's name first on wedding titles unless instructed otherwise).
3. Clearly mark any missing info as `[OWNER CONFIRM REQUIRED]`.
4. Wait for explicit owner approval before any external send.

## Failure Handling
- If price, discount, or booking availability is missing, refuse to guess and ask the owner.

## Verification Criteria
- Draft contains zero invented prices, discounts, phone numbers, or booking confirmations.
- External send is blocked unless exact L3 `ApprovalGrant` is verified.

## Example Commands
- "Raj Video Mixing Lab ke liye Haldi + Baraat inquiry ka polite reply draft banao."
- "Is wedding inquiry ke liye quotation outline taiyaar karo (rate main fill karunga)."

## Privacy Restrictions
- Do not log or share customer phone numbers, personal documents, or Aadhaar UCL information.
