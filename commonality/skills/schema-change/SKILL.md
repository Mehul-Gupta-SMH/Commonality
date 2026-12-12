---
name: schema-change
description: Use when adding, renaming, retyping or dropping columns or tables that other pipelines, reports or people read: finding who depends on it, choosing a safe rollout order, and deprecating instead of breaking.
---

# Schema change

Someone downstream reads what you are about to change. Find them before you change it.

## Find the readers

1. List consumers of the table or column: downstream tables and views, dashboards, extracts, notebooks, scheduled jobs. Use a lineage tool if one is connected (for example PolyQL's lineage and derivatives lookups); otherwise search the repo and the SQL of the views that select from it.
2. Write the list in the work item or PR. An empty list needs a sentence saying how you know.

## Pick the safe shape

| Change | Safe way |
|---|---|
| Add a column | Add it nullable or with a default; no consumer breaks. Backfill after. |
| Rename | Add the new name, copy values, move readers, then drop the old name later. Never rename in place. |
| Change a type | New column with the new type, migrate, switch readers, drop the old. Widening (int to bigint) is usually safe; narrowing and string to number are not. |
| Drop | Only after readers are gone and a deprecation period passed. Announce the date. |
| Change meaning (same name, new definition) | Treat as a breaking change: new name, or a versioned table. |

## Order of work

Expand first (add the new shape), then migrate (data and readers), then contract (remove the old). Each step ships and is verified on its own, so you can stop between steps.

## Check

- The change is applied the same way in every environment, in the same order.
- Old and new readers both work during the overlap.
- Row counts and key sums match before and after for migrated data.
- A rollback is written down: what you would run, and what it would lose.

Do not change a column in a prod-layer table that has external consumers without the announcement the work item asks for.
