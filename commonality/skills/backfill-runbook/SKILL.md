---
name: backfill-runbook
description: Use when re-loading or correcting historical data in a warehouse or lakehouse table (a backfill, reprocess or restatement): choosing the window, making it safe to re-run, and proving the result.
---

# Backfill runbook

A backfill rewrites history that people already rely on. Plan it so it can be stopped, re-run and undone.

## Before running

1. **Window.** State the exact range and the partition or key it maps to ("2026-01-01 to 2026-01-31, by `event_date`"). An open-ended backfill is not a plan.
2. **Re-runnable write.** The load must give the same result when run twice: `MERGE` on the business key, `INSERT OVERWRITE` of whole partitions, or `DELETE` the window then `INSERT` in one transaction. A plain `INSERT ... SELECT` into a populated range duplicates rows. The `data.backfill-idempotent` rule checks for this.
3. **Dry run.** Count the rows the source would write and compare with what the target holds for the window. Know the expected delta before touching the target.
4. **Undo.** Name the way back: a table snapshot or time-travel version taken first, or the previous partitions kept aside. No undo, no run.
5. **Blast radius.** List downstream tables, dashboards and extracts that read the window. Tell their owners if numbers will change.

## Running

- Go in chunks (one day or partition at a time), not one giant statement, so a failure costs one chunk.
- Record progress (a watermark or a log of finished chunks) so a restart resumes instead of starting over.
- Never run against production without the approval the work item asks for. Say which environment you ran in.

## Dimensions and history

Do not backfill an SCD2 dimension by overwriting current rows. Rebuild the history with correct `effective_from` / `effective_to` / `is_current`, then re-point fact rows whose foreign keys depended on the old versions.

## Prove it

Report, for the window: source rows vs target rows; sums of the two or three measures that matter; duplicate count on the table's grain (must be 0); null rate of key columns before vs after. If any number is unexpected, stop and say so; do not explain it away.
