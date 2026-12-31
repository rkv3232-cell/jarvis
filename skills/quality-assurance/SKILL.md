---
name: quality-assurance
description: Real-user functional testing, negative-case checks, evidence labeling, and regression reporting for JARVIS features.
permission_level: L2
allowed_tools:
  - project.build_check
  - health.check
  - file.create_qa
requires_approval: false
privacy_class: qa_isolated
executable: false
---

## Purpose
Execute honest, isolated QA verification across positive and negative paths and report results with exact evidence labels.

## Activation Conditions
- Owner requests testing, regression checks, or pre-release certification of a JARVIS module.

## Required Inputs
- Scope/module, synthetic test fixtures (no real PII/secrets), and isolated workspace path.

## Allowed Tools
- `project.build_check`
- `health.check`
- `file.create_qa`

## Permission Level
- **L2** inside isolated QA workspace; real payments, public publishes, third-party sends, and prod wipes are **L4 blocked**.

## Execution Procedure
1. Run syntax/import checks and isolated automated tests using synthetic fixtures.
2. Test negative cases (missing auth, offline target, duplicate retry, invalid config, injection).
3. Label every result accurately: `LIVE_E2E`, `LIVE_API`, `ISOLATED_TEST`, `MOCKED`, or `STATIC_ONLY`.
4. Never hide failures or count skipped tests as passed.

## Failure Handling
- Preserve failure outputs verbatim (sanitized) and record exact reproduction steps.

## Verification Criteria
- Full counts reported honestly (`PASS`, `FAIL`, `SKIPPED`, `BLOCKED`, `NOT_RUN`).

## Example Commands
- "Phase 1 foundation ka poora QA test suite run karke report banao."

## Privacy Restrictions
- Use synthetic test fixtures only; never copy real secrets or private DB rows into QA reports.
