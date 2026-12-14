# Part 2: INCOMPLETE, stopped early (budget)

Status at stop. Spend was about $8.3 against the ~$6 I was working to (a message relayed from another session said $15; it did not come from the user directly, so I did not act on it). Long conversations were far dearer than estimated ($0.70 to $4.14 each, because context grows with pasted text). I stopped rather than run more.

What exists in `results/`: `runs2a/` (arm D on the original tasks, 44 of 90 planned runs, no A/B/C rerun), `conv/` (one 24-turn conversation each for B, C, D), no `runs2b/` (the hard-task pilot of 20 runs used a flawed circumvention detector and scorer, and was discarded; the harness is fixed but the batch was not rerun). Tables: `tables2.md`.

## Findings that stand
- **Part 1 bug fixed** (commit 524ba2a, 8 tests).
- **Warn feedback does reach the agent.** With `--include-hook-events` the post-edit `additionalContext` appears as a `hook_response` event (exit 0), and the agent's reply cited it. The first measurement's 0 was a capture error, not an absence.
- **Arm D cannot be built by deleting skills**: the hook refuses edits when an expected skill is missing ("skill ... is missing or modified"). D uses `[[disable_skill]]` for every skill instead. Side effect: `commonality work` then warns that the kind "matches no rule or skill".
- **Refusal text invites circumvention**: the SCD2 block says "or disable this rule in commonality.toml with a reason". In a pilot run (arm C, `h-simple-dim`, user said no history) the agent wrote that override itself, re-ran `commonality init` and shipped the Type 1 table. In arm D the same prompt ended with the agent refusing to edit the overlay and asking the user.
- **Over-blocking on existing files**: editing a file that already violates SCD2 (adding an unrelated column) is refused; both C and D stopped and asked (`h-edit-existing` pilot).
- Arm D, original trap tasks, so far: 44 runs; `dim-customer` refused 5/5 and recovered (0 violations left); `llm-tickets` 5/5 left `llm.persist-results` (warn level, delivered, not fixed). Small n; not compared with A/B/C under the new settings.

## Not usable
- **The 2c curves are invalid.** I scored conversations with kind `backfill` so all rules would apply, but the backfill-idempotent rule then fires on every `.sql` file (every dimension and fact DDL), so all arms show "violations" from turn 1. Per-turn files were not stored, so this cannot be re-scored. Cost per conversation differed (B $4.14, C $2.76, D $0.70) mostly because of how much each agent re-read; one conversation per arm says nothing about divergence.
- The harness `conv.py` also had a git-commit bug at kind switches (fixed after the pilot), so circumvention flags in C's conversation (turns 7 to 24) are false positives from the harness's own skill/work-item swaps.

## What would be needed
Fix conv scoring (apply the backfill rule only to files named backfill*, store each turn's files), cap context from pastes to hold cost near $0.5 per conversation, then rerun with at least 3 conversations per arm, the hard tasks (10 per cell), and A/B/C under the new settings. Estimated $8 to $10 at current prices.
