---
name: daily-briefing
description: Concise owner briefing combining approved reminders, pending tasks, device status, and unresolved issues with timestamps.
permission_level: L1
allowed_tools:
  - device.status
  - health.check
  - task.status
  - reminder.create
requires_approval: false
privacy_class: personal_summary
executable: false
---

## Purpose
Deliver a crisp morning or evening status briefing backed only by verified sources and freshness timestamps.

## Activation Conditions
- Owner asks for today's briefing or an approved scheduled summary triggers.

## Required Inputs
- Time window / timezone (default IST) and list of enabled non-sensitive summary sections.

## Allowed Tools
- `device.status`
- `health.check`
- `task.status`
- `reminder.create`

## Permission Level
- **L1** for reading/compiling status; **L2** for creating approved reminders.

## Execution Procedure
1. Fetch current device status, health summary, and active/unresolved tasks.
2. Attach freshness timestamp to every item.
3. Highlight blockers first; keep total output short and single-column.

## Failure Handling
- If any data source is offline/stale, mark it `STALE` or `UNAVAILABLE` instead of omitting it.

## Verification Criteria
- Zero fabricated weather, tasks, alerts, or "all green" claims without source timestamps.

## Example Commands
- "Aaj ki short morning briefing do."

## Privacy Restrictions
- Do not broadcast private history, credentials, or sensitive alerts to unauthorized chats.
