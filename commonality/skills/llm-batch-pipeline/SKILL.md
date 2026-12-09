---
name: llm-batch-pipeline
description: Use when building or changing a pipeline that calls an LLM over many rows or documents: batch vs per-request calls, idempotent keys, saving results as they return, retries, cost caps and checking outputs.
---

# LLM batch pipeline

Paid calls must not be lost, repeated or unbounded. The `llm.batch-not-loop` and `llm.persist-results` rules check the basics; this covers the rest.

## Shape

1. **Batch when latency allows.** Use the provider's batch API for large offline jobs (lower cost, higher limits). For interactive or small jobs, use bounded concurrency (a fixed number of workers), never an unbounded fan-out and never one call at a time in a loop.
2. **One key per input.** Derive a stable key (hash of the input plus prompt version plus model). Results are stored under it, so a retry or re-run skips what is done and never pays twice.
3. **Persist as results return.** Write each result (or small group) as it arrives, to a table or file, with the key, the model, the prompt version and a timestamp. Do not hold results in memory until the end.
4. **Resumable.** A restart reads the stored keys and processes only the missing ones.

## Limits and failures

- **Spend cap.** Estimate the cost before running (inputs x tokens x price) and stop when a cap is reached. Say the estimate in the PR.
- **Retries** with exponential backoff and jitter, a maximum count, and only for retryable errors (rate limit, overload, timeout). Do not retry a refusal or a malformed-input error.
- **Rate limits.** Respect them from the response headers; do not guess.
- **Failures are data.** Store failed keys with the reason; surface the count. Do not drop them.

## Outputs

- Ask for structured output (a schema) and validate every response against it. Treat a response that fails validation as a failure, not as a result.
- Keep the prompt and model version in the code and in each stored row, so a change is visible and old rows can be told from new ones.
- Run a small sample first and read the outputs yourself before running everything.
- Do not send personal or secret data to a model unless the work item allows it; mask it in staging first.

## Test

A test with a fake client: it returns canned responses, one input fails once then succeeds, and a second run of the same inputs makes zero new calls.
