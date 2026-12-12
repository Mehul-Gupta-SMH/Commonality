---
name: handoff-note
description: Use when finishing a task, or stopping before it is finished: write the note the next person (or agent) needs: what changed, what was verified, what was skipped, and what could go wrong.
---

# Handoff note

The next reader has not seen this session. Write what they need to trust the work or to continue it. Put it in the PR description (or the work item's notes if no PR), not only in chat.

## Contents

1. **Done.** What changed, in plain words, with the files or tables touched.
2. **Verified.** What you ran and what it showed: test results, row counts, reconciliation numbers. Give the numbers. If you did not run something, say so; never imply a check you did not do.
3. **Skipped or not checked.** Each shortcut taken, with its limit and when to upgrade it. Include anything you could not reach (a service, an environment, a permission).
4. **Risks.** Data that changed or would change, downstream readers affected, anything hard to undo, and the undo.
5. **Next.** The next step, if any, and who or what it waits on.

If the work came from a ticket, post the same note there in brief with the `update-ticket` skill.

## Style

- Short and specific: numbers, names, dates. No history of how you got there.
- Lead with the one thing the reader must know (for example "backfill not yet run in prod").
- If the work is partial, say exactly where it stopped so it can resume without guessing.
- If a memory tool is connected (for example CommonMemo), record the decisions and open questions there too.
