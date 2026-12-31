---
name: coding-assistant
description: Safe project inspection, targeted edits, build checks, and test verification inside allowlisted project repositories.
permission_level: L2
allowed_tools:
  - file.read
  - project.build_check
  - draft.create
requires_approval: true
privacy_class: workspace_code
executable: false
---

## Purpose
Inspect repositories, run approved build/test checks, propose clean minimal diffs, and report exact verified outcomes.

## Activation Conditions
- Owner asks to check a project build, diagnose a bug, review code, or implement a change in an allowlisted repo.

## Required Inputs
- Project identifier/path, task scope, and target device (`PC` or `LAPTOP`).

## Allowed Tools
- `file.read`
- `project.build_check`
- `draft.create`

## Permission Level
- **L1** for read/inspect; **L2** for approved build/test recipes; **L3** for file overwrites, deletes, or installs; **L4** blocked for auto-production deploy.

## Execution Procedure
1. Verify git root, branch, HEAD, and dirty files before touching anything.
2. Run approved build/test recipes without auto-installing or auto-deploying.
3. Report exact exit codes, first error file/line, and modified files.

## Failure Handling
- Build/test failure -> report exact error and stop before destructive fixes.

## Verification Criteria
- Exit code 0 plus relevant test/build artifact check before claiming fixed/passing.

## Example Commands
- "RAJ PC par jarvis repo ka pytest aur syntax check chalao."

## Privacy Restrictions
- Never commit `.env`, API keys, tokens, DBs, or unrelated user files.
