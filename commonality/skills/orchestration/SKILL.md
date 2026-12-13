---
name: orchestration
description: Use when creating or changing scheduled or long-running pipelines in Airflow or Temporal: choosing between them, designing steps that are safe to retry and re-run, timeouts, backfills, and testing the DAG or workflow.
---

# Orchestration

An orchestrator runs your code more than once: retries, reruns, backfills, replays. Design for that before writing the first task.

## Choose

If the repo already uses one, use it. Do not introduce a second orchestrator.

| | Airflow | Temporal |
|---|---|---|
| Shape of work | Scheduled batch pipeline: a graph of tasks per time window | Long-running, event-driven process that must survive crashes and can wait days |
| Unit of work | Task in a DAG, run per schedule tick or data interval | Activity called from workflow code |
| Typical trigger | Schedule, or an upstream asset (called a dataset before Airflow 3) | An event, API call or signal, one run per business key |
| State | Task state in the metadata database | The workflow's full event history; code is replayed |
| Fits data work when | Daily or hourly loads, dbt or Spark runs, backfills by date | Multi-step processes with waits, approvals, retries across systems, per-entity orchestration |

Do not use either to move rows. They coordinate; the warehouse, Spark or dbt does the heavy work.

## Settle before code

Write one line for each in the work item or PR.

1. **Trigger and unit.** What starts a run, and what does one run process (a date interval, an event, an entity id)?
2. **Re-run safety.** Is every step safe to run twice? Writes go to a key or a partition and replace it; they never blindly append.
3. **Failure.** How many retries, what backoff, which errors are not retryable, and a timeout on every step. No step may wait forever.
4. **Backfill.** How is a past window reprocessed without duplicates, and who may start one?
5. **Ownership.** Who is alerted when it fails, and by when must it succeed?

## Keep it thin

- Pass references between steps (a path, a partition key, an id), not data. Large values in task results or workflow payloads hit hard limits and slow everything.
- Secrets come from the platform's secret store or connections, never from code or the DAG file.
- One step, one job: a step that extracts, transforms and loads cannot be retried in parts.

## Then the details

- Airflow: [references/airflow.md](references/airflow.md)
- Temporal: [references/temporal.md](references/temporal.md)

Two warn-level rules check the most common mistakes in Python files: a dynamic `datetime.now()` at the top of a DAG file, and non-deterministic calls inside Temporal workflow code. They are regex heuristics and miss some cases; the references are the real guidance.
