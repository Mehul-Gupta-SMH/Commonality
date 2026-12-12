# Airflow

## DAG files are parsed constantly

The scheduler imports every DAG file again and again. Anything at the top level runs on each parse.

- No database, API or file reads at the top level. No heavy imports you can defer into the task.
- No `datetime.now()` or `pendulum.now()` for `start_date`. A moving start date means the DAG never has a stable first run. Use a fixed date.
- Build the DAG from static configuration. If you generate tasks in a loop, the loop must be cheap and deterministic.

## Time: use the data interval, not the clock

A run covers a data interval. Read the interval from the run's context (templated values such as `data_interval_start` and `data_interval_end`, or `ds` for the date), not from `now()`. Then a rerun or a backfill processes the same window and gives the same result.

Set these on the DAG explicitly, so a change of default does not change behavior:

- `start_date`: fixed.
- `schedule`: the cadence.
- `catchup`: whether missed intervals run. Say which you want.
- `max_active_runs`: how many intervals may run at once. Use 1 when runs depend on each other.

## Tasks

- **Idempotent.** A task writes its interval's partition or key and replaces it. Clearing and re-running a task must not duplicate rows.
- **Small and single-purpose,** so a retry repeats little.
- **Retries and timeouts** on every task: `retries`, `retry_delay` (with backoff for flaky services), `execution_timeout`. Set a DAG-level timeout too.
- **XCom carries small metadata** (a path, a count, a key), never datasets.
- **Sensors** wait for something external. Use reschedule mode or a deferrable operator so a waiting sensor does not hold a worker slot. Always give a timeout.
- **Pools** limit concurrency against a shared resource (a database, an API with a rate limit).
- **`depends_on_past`** makes each run wait for the last. Use it only when a run truly needs the previous run's output; one failure then stalls every later run.
- **Heavy work** runs elsewhere (the warehouse, Spark, dbt, a container). The task submits it and waits.
- Follow the repo's style: TaskFlow functions or classic operators, whichever the codebase already uses.

## Operations

- Set `owner`, `tags` and failure alerts (callback or email) on the DAG's default arguments, so someone is told.
- SLAs and freshness checks belong with the data-quality checks, not only in the DAG.
- Backfill with the platform's backfill command for a stated date range, one window at a time if downstream tables are not partition-safe.

## Test

- An import test: load the DAG folder and assert there are no import errors. It catches most broken DAGs.
- A structure test: the expected tasks exist, dependencies are as intended, every task has retries and a timeout.
- Run the idempotent step twice on a small interval and check the row count is the same.
