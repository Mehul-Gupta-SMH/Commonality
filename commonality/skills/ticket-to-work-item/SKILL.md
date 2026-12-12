---
name: ticket-to-work-item
description: Use at the start of a task that comes from a ticket (for example an Azure DevOps work item or a Jira issue) and no commonality work item is active: turn the ticket into a work-item TOML with a kind, an edit scope and acceptance notes, then activate it.
---

# Ticket to work item

Rules and skills are chosen by the active work item. Without one, only the baseline applies. Make the work item before you change code.

## Steps

1. Read the ticket: title, description, acceptance criteria, linked items. If something needed to decide the kind or scope is missing, ask once; do not guess a wide scope.
2. Choose the `kind`:

| Kind | Use for |
|---|---|
| `backfill` | Reloading or restating historical data |
| `model` | New or changed fact, aggregate or mart tables |
| `dimension` | New or changed dimension tables (history, keys) |
| `schema-change` | Columns or tables other readers depend on |
| `pipeline` | Other data pipeline or SQL transformation changes |
| `orchestration` | Airflow DAGs, Temporal workflows and other scheduling or orchestration code |
| `llm-pipeline` | Anything that calls an LLM over data |

If two fit, take the riskier one. If none fit, use the closest and say so in `notes`.

3. Set `scope` to the narrowest globs that cover the files the ticket needs (`warehouse/orders/*`, not `*`). A scope that needs to grow later is a conversation, not an edit.
4. Write the file, named for the ticket:

```toml
id = "DE-142"                      # the ticket id, as the team writes it
kind = "backfill"
scope = ["warehouse/fact_sales/*", "tests/fact_sales/*"]
notes = "Re-load fact_sales for 2026-01. Acceptance: row counts match source; safe to re-run."
```

5. Activate it: `commonality work DE-142.toml`. Commit `.commonality/work-item.toml` and `.claude/skills/` with the change.
6. Tell the user the kind, the scope and why, in two lines, before you start.

## Do not

- Do not change the scope or kind of a ticket that is already active on the base branch; CI pins it. Ask for the change to be merged first.
- Do not copy the whole ticket into `notes`; keep the acceptance criteria and any constraint that affects the work.
