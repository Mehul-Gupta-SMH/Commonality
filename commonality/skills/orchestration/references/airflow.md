# Airflow

Checked against the Airflow 3.x documentation source (apache/airflow `main`, 3.5.0). Where 2.x differs, it is noted.

## DAG files are parsed constantly

The scheduler imports every DAG file again and again. Anything at the top level runs on each parse.

- No database, API or file reads at the top level. No heavy imports you can defer into the task.
- No `datetime.now()` or `pendulum.now()` for `start_date`. A moving start date means the DAG never has a stable first run. Use a fixed date.
- Nothing that changes between parses may reach a DAG or task argument: `now()`, random values, changing environment variables, also via `default_args`. Each change creates a new serialized DAG version (Airflow 3).
- Build the DAG from static configuration. If you generate tasks in a loop, the loop must be cheap and deterministic.

## Time: use the data interval, not the clock

A run covers a data interval. Read the interval from the run's context (templated values such as `data_interval_start` and `data_interval_end`), not from `now()`. Then a rerun or a backfill processes the same window and gives the same result. `ds` is derived from `logical_date`, which a run may not have; prefer the interval values.

In Airflow 3 a bare cron string or preset (`schedule="@daily"`) uses `CronTriggerTimetable`: the run starts at the cron time and has no contiguous window. If the task needs a window, pass `CronDataIntervalTimetable(...)` explicitly (from `airflow.sdk`), or set `[scheduler] create_cron_data_intervals = True`. A manually triggered run's data interval need not match its `logical_date`.

Set these on the DAG explicitly, so a change of default does not change behavior:

- `start_date`: fixed. With a data-interval timetable the first run starts one period after it.
- `schedule`: the cadence.
- `catchup`: whether missed intervals run. Default is `False` in Airflow 3 (`[scheduler] catchup_by_default`) and `True` in 2.x. Say which you want.
- `max_active_runs`: how many intervals may run at once. Use 1 when runs depend on each other.

## Tasks

- **Idempotent.** A task writes its interval's partition or key and replaces it. Clearing and re-running a task must not duplicate rows.
- **Small and single-purpose,** so a retry repeats little.
- **Retries and timeouts** on every task: `retries`, `retry_delay` (with backoff for flaky services), `execution_timeout`. Set a DAG-level timeout too.
- **XCom carries small metadata** (a path, a count, a key), never datasets.
- **Sensors** wait for something external. The default `poke` mode holds a worker slot for the whole wait; use `mode="reschedule"` or a deferrable operator instead. Always give a `timeout` (measured from the first attempt).
- **Pools** limit concurrency against a shared resource (a database, an API with a rate limit). Tasks without a pool use `default_pool`.
- **`depends_on_past`** makes each run wait for the last. Use it only when a run truly needs the previous run's output; one failure then stalls every later run.
- **Heavy work** runs elsewhere (the warehouse, Spark, dbt, a container). The task submits it and waits.
- Follow the repo's style: TaskFlow functions or classic operators, whichever the codebase already uses.

## Operations

- Set `owner`, `tags` and failure alerts (callback or email) on the DAG's default arguments, so someone is told.
- SLAs were removed in Airflow 3. Use Deadline Alerts (`DeadlineAlert`, added in 3.1, marked experimental) for "not finished by", and keep freshness checks with the data-quality checks.
- Backfill with `airflow backfill create` (or the UI) for a stated date range. Choose the reprocessing behavior (missing, failed or all runs) and set the backfill's own `max_active_runs`; use 1 if downstream tables are not partition-safe.

## Test

- An import test: load the DAG folder with `DagBag` (`airflow.dag_processing.dagbag`) and assert `import_errors == {}`. It catches most broken DAGs.
- A structure test: the expected tasks exist, dependencies are as intended, every task has retries and a timeout.
- Run the idempotent step twice on a small interval and check the row count is the same.
