---
name: sql-review
description: Use when writing or reviewing SQL for a warehouse or lakehouse: join fan-out, NULL handling, filters that change join meaning, partition pruning, and checking results for correctness before trusting them.
---

# SQL review

Read each query for what it would silently get wrong.

## Correctness

- **Fan-out.** Before a join, know the grain of both sides and the join key's uniqueness on each. A one-to-many join repeats the left row; any `SUM` after it overcounts. Check: row count and key sum before and after the join.
- **Join type.** An inner join drops unmatched rows without a warning. A `WHERE` on the right table of a `LEFT JOIN` turns it into an inner join; put that condition in the `ON` clause.
- **NULL.** `NULL = NULL` is not true; `NOT IN` with a NULL in the list returns nothing; `COUNT(col)` skips NULLs, `COUNT(*)` does not; arithmetic with NULL gives NULL. Say what you want NULL to mean.
- **Duplicates.** `DISTINCT` to make a join "work" hides a grain bug; fix the grain.
- **Time.** State the time zone. Use half-open ranges (`>= start AND < end`), not `BETWEEN`, for timestamps. A date is not a timestamp.
- **Windows.** An `ORDER BY` inside a window with ties is not deterministic; add a tiebreaker column. For latest-row-per-key use `ROW_NUMBER()` and filter `= 1`.
- **Integer division and rounding.** Cast before dividing; round only at the last step.

## Performance

- Filter on the partition or clustering column directly (not wrapped in a function) so the engine can skip data.
- Select the columns you need, not `SELECT *`, in anything that runs on a schedule.
- Filter and aggregate before joining when it shrinks the input; do not join first and filter after.
- Never scan raw landing data repeatedly; read it once into staging.

## Style that prevents bugs

- One CTE per idea, named for what it holds (`orders_deduped`), not `t1`.
- Qualify every column with its table alias when more than one table is in the query.
- Write the grain of the result as a comment at the top of the query.

## Before you call it done

Run it on a small window. Compare counts and totals with a number you trust (the source, a previous report). If you have no number to compare with, say so in your report.
