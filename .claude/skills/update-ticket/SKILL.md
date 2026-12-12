---
name: update-ticket
description: Use when work tied to a ticket (Jira, Azure DevOps or similar) starts, is blocked, or finishes: post a factual progress comment and move the status, only on the ticket in the active work item, and never close it without evidence.
---

# Update the ticket

The ticket is where other people learn what happened. Keep it true, short and only about this work.

## Which ticket

The active work item's `id` is the ticket. Update that one. Do not touch other tickets, even linked or parent ones, unless asked. If there is no active work item, ask which ticket before writing anything.

## How

- Use the tracker tool that is connected (an MCP server, `az boards`, a Jira CLI or API). Do not invent endpoints or credentials. Never paste a token into a comment.
- If no tool can reach the tracker, do not pretend. Write the comment and the status change as text the person can paste, and say that is what you did.
- **Read the ticket first**: its current status, its last comments, its acceptance criteria. Do not post what is already there, and do not repeat yourself if you are re-run.

## When

| Moment | Comment | Status |
|---|---|---|
| Starting | One or two lines: the plan and the scope (the kind and the paths) | To the team's "in progress" state |
| Blocked | What is blocked, what you tried, what you need and from whom | Leave, unless the team has a "blocked" state |
| Finished | The [handoff note](../handoff-note/SKILL.md) in brief: what changed, what was verified (with numbers), what was skipped, risks, link to the pull request | To the team's "in review" or "ready" state |

Status names differ by team and workflow. Read the transitions the ticket actually allows; do not guess a state name.

## Do not

- **Do not close, resolve or mark a ticket done** unless the work item's `notes` say the agent may. Move it to review and leave the closing to the person who accepts the work.
- Do not change assignee, priority, estimates, sprint, labels or fields you were not asked to change.
- Do not write anything you did not do or check. "Tests pass" needs a run behind it; if you did not run something, say so.
- No secrets, personal data or raw production data in a comment.
- Do not comment on every small step. A start, a blocker and a finish are enough.

## Shape of a good comment

```
DE-142: backfill of fact_sales for 2026-01 done in staging, not yet in prod.
Verified: source rows 1,204,311 = target rows 1,204,311; SUM(amount) matches;
0 duplicate keys on (order_id, line_no). Re-run is safe (partition overwrite).
Skipped: no check on the 2025-12 partition (out of scope).
Risk: prod run needs the window agreed with finance. PR: <link>
```

Short, specific, numbers, one next step.
