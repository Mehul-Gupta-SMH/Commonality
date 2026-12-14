# Temporal

Checked against the Temporal docs source (temporalio/documentation `main`) and the Python SDK (`temporalio` 1.38.0). Code names below are the Python SDK's.

## The rule that explains the rest

Workflow code is **replayed**. To rebuild a workflow's state, Temporal re-runs your workflow function against its recorded history and expects it to make the same decisions in the same order. Workflow code must therefore be deterministic. Everything that is not goes in an **activity**.

## Inside a workflow, never

- Read the system clock (`datetime.now()`, `time.time()`). Use `workflow.now()`.
- Use randomness or generate ids (`random`, `uuid.uuid4()`). Use `workflow.random()` and `workflow.uuid4()`.
- Call the network, a database or the file system.
- Block (`time.sleep`) or start your own threads. Use `await workflow.sleep(...)` (or `asyncio.sleep`), which is a durable timer.
- Read or write global mutable state, or depend on iteration order of unordered collections.

If you need any of these, call an activity, or use the SDK's equivalent that records its result in the history.

## Activities

Activities do the side effects: API calls, database writes, warehouse jobs.

- **At-least-once.** An activity can run more than once. Make it idempotent: pass an idempotency key (the docs suggest the workflow run id plus the activity id: `activity.info().workflow_run_id`, `.activity_id`), or write to a key or partition and replace it.
- **Set timeouts.** Python requires `start_to_close_timeout` or `schedule_to_close_timeout`; the docs strongly recommend start-to-close. Choose it from how long one attempt should take, not a large default. Schedule-to-close (default: none) bounds all attempts together.
- **Set the retry policy.** The default retries an activity without limit (1 s initial interval, backoff 2.0, max interval 100 s). Set `maximum_attempts` or a schedule-to-close timeout, and list the `non_retryable_error_types` (bad input will not fix itself).
- **Heartbeat** long-running activities (`activity.heartbeat()` plus a `heartbeat_timeout`) so a stuck one is detected and so they can resume from progress.
- **Keep payloads small.** Pass ids, paths and keys. Large inputs and results hit size limits and bloat the history.

## Identity and input

- Use a **workflow id derived from the business key** (an order id, a table and date). A second start while one is open fails by default (conflict policy); after it closes, a new start is allowed by default (reuse policy `Allow Duplicate`). Set both policies to what you want, and remember closed workflows are only checked within the namespace's retention period.
- **Signals** send input to a running workflow; **queries** read its state and must not change it; **updates** do both with a result, and an optional validator can reject one before it enters the history. Signal-with-start creates the workflow if it is not running.
- A **timer** (the SDK's sleep) is durable: it survives restarts and can last days.

## Long histories and change

- A workflow's history is limited: a warning at 10,240 events, termination above 51,200 events (also above 2,000 updates or 10,000 signals). A loop that runs for ever must **continue as new** after a bounded number of iterations; `workflow.info().is_continue_as_new_suggested()` says when the server wants it.
- **Changing workflow code while executions are running** can break replay. Gate the change with `workflow.patched("id")`, later `workflow.deprecate_patch("id")` once old executions are gone, or use Worker Versioning (pin running workflows to the Worker version they started on). Keep old branches until old executions finish.
- **Test with replay.** Export real histories and replay them against the new code in CI (`temporalio.worker.Replayer`); a non-determinism error there means you would have broken running workflows.

## Data engineering use

- Good fit: a multi-step process across systems with waits, retries and per-entity state (onboarding a table, a reconciliation with an approval, a long migration).
- Poor fit: high-volume per-row work, or a plain daily load. Use the warehouse or Airflow for those, and let Temporal coordinate.
- Run workers where they can reach what the activities need, and size task queues to the activity load.

## Test

- Unit-test activities as plain functions with a fake client.
- Test the workflow with `WorkflowEnvironment.start_time_skipping()` and mocked activities (same name and signature as the real ones), including a failing activity that then succeeds. `ActivityEnvironment` runs an activity with a mocked context.
- Replay test against recorded histories before deploying a change.
