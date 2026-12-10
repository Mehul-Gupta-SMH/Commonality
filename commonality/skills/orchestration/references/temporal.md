# Temporal

## The rule that explains the rest

Workflow code is **replayed**. To rebuild a workflow's state, Temporal re-runs your workflow function against its recorded history and expects it to make the same decisions in the same order. Workflow code must therefore be deterministic. Everything that is not goes in an **activity**.

## Inside a workflow, never

- Read the system clock (`datetime.now()`, `time.time()`). Use the SDK's workflow time.
- Use randomness or generate ids (`random`, `uuid.uuid4()`). Use the SDK's workflow random and id helpers.
- Call the network, a database or the file system.
- Block (`time.sleep`) or start your own threads. Use the SDK's durable timer and its async primitives.
- Read or write global mutable state, or depend on iteration order of unordered collections.

If you need any of these, call an activity, or use the SDK's equivalent that records its result in the history.

## Activities

Activities do the side effects: API calls, database writes, warehouse jobs.

- **At-least-once.** An activity can run more than once. Make it idempotent: pass an idempotency key, or write to a key or partition and replace it.
- **Set timeouts.** An activity needs a start-to-close timeout. Choose one for each activity from how long it should take, not a large default.
- **Set the retry policy.** Maximum attempts, backoff, and the error types that are not retryable (bad input will not fix itself).
- **Heartbeat** long-running activities so a stuck one is detected and so they can resume from progress.
- **Keep payloads small.** Pass ids, paths and keys. Large inputs and results hit size limits and bloat the history.

## Identity and input

- Use a **workflow id derived from the business key** (an order id, a table and date). Starting the same id twice then does not run the same job twice. Decide what a second start should do.
- **Signals** send input to a running workflow; **queries** read its state and must not change it; **updates** do both with a result.
- A **timer** (the SDK's sleep) is durable: it survives restarts and can last days.

## Long histories and change

- A workflow's history has hard size limits. A loop that runs for ever must **continue as new** after a bounded number of iterations.
- **Changing workflow code while executions are running** can break replay. Use the SDK's versioning mechanism for the change, and keep old branches until old executions finish.
- **Test with replay.** Record or export real histories and replay them against the new code in CI; a non-determinism error there means you would have broken running workflows.

## Data engineering use

- Good fit: a multi-step process across systems with waits, retries and per-entity state (onboarding a table, a reconciliation with an approval, a long migration).
- Poor fit: high-volume per-row work, or a plain daily load. Use the warehouse or Airflow for those, and let Temporal coordinate.
- Run workers where they can reach what the activities need, and size task queues to the activity load.

## Test

- Unit-test activities as plain functions with a fake client.
- Test the workflow with the SDK's test environment and mocked activities, including a failing activity that then succeeds.
- Replay test against recorded histories before deploying a change.
