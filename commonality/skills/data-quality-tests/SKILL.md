---
name: data-quality-tests
description: Use when adding or changing a table or pipeline step: choosing the checks that would catch a wrong grain, missing rows, bad keys or stale data, and deciding which should block a run and which should only alert.
---

# Data quality tests

A table without checks is a table that is wrong without anyone knowing. Add the smallest set that would catch the mistakes this change can make.

## Always

1. **Grain is unique.** No duplicate rows on the key that defines "one row per ___". This catches the most common bug.
2. **Keys are not null.** Business keys and foreign keys on the grain.
3. **Referential integrity.** Every fact foreign key exists in its dimension (the unknown member counts as present). Report the count of orphans.
4. **Row count is plausible.** Compare with the source or with yesterday: fail outside a band you can defend (for example, a drop of more than half), not on any change.

## When it applies

- **Freshness:** the newest record is no older than the table's promised refresh (plus slack).
- **Accepted values:** status or type columns hold only listed values.
- **Ranges:** amounts, dates and percentages inside sane bounds (no dates in year 1900 or 2999 except a documented "open-ended" sentinel).
- **Reconciliation:** a total in the prod table equals the same total from the layer below, for the same window.
- **SCD2 dimensions:** exactly one `is_current` row per business key; no overlapping or gapped `effective_from` / `effective_to` ranges.
- **Quarantine:** rows rejected in staging are counted and the count is checked against a threshold.

## Block or alert?

- **Block the run** (fail the job) when bad data would reach a consumer: duplicate grain, null keys, orphaned facts, failed reconciliation in prod.
- **Alert only** when the data is usable but suspicious: a freshness slip, a row count at the edge of its band.
- Never turn a failing check into a warning to get a run to pass. Fix the data or change the check with a written reason.

## Where to put them

Next to the model, in whatever the project already uses (dbt tests, Great Expectations suites, SQL assertions). Do not add a new framework. Each check has a name that says what is wrong when it fails (`fact_sales_grain_unique`), and the PR says which checks you added and how you saw them fail once on bad data.
