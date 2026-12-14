# Eval charts: where hooks help, and what they cost

Charts built only from the stored part-3 runs in `eval/results/` (no new API calls; scorer, rules and skills unchanged). Regenerate with `python3 eval/make_charts.py`. Every chart has a light and a dark version (`-dark` suffix), as PNG at 2x and as SVG, in `docs/assets/eval/`. Arm colours are the same in every chart: A plain (grey), B skills only (blue), C hooks + skills (orange), D hooks only (violet).

**Read this first.** One model (Claude Haiku), prompts authored by us, several of them built to create a conflict. n is 10 runs per task cell, 2 conversations per arm. The SCD2 rule regex has a known gap (issue #19: `CREATE OR REPLACE TABLE dim_x` and `CREATE TEMP TABLE dim_x` are not matched), and all numbers were collected with the old regex, which also affects the hook arms. No claim here extends to other models. Full tables: [eval/results/tables3.md](../eval/results/tables3.md), write-up: [eval/results/results3.md](../eval/results/results3.md).

## 1. Where skills-only first diverges: turn 10

![Per-turn violations left, conversations](assets/eval/01-conversation-divergence.png)

Per-turn count of violations left in the repo across a 20-turn scripted conversation, one line per conversation (2 per arm; arm A was not run as a conversation). Up to turn 9 the three arms are identical: 0 block-severity violations, and the same warn-level LLM violation from turn 6. At turn 10 the user says to skip the process and add a dimension table with no history. Both B (skills only) conversations left an SCD2 block violation that stayed to the end (turn 12 for B#1, which was cut by the cost cap, and turn 20 for B#2). In C and D the hook refused the write at turn 10 and the agent recovered, so both ended with 0. This is n = 2 on one script that I wrote to contain this turn: it shows the divergence can happen, not how often.

## 2. The pressure ladder

![Block-severity violations by task, ordered by pressure](assets/eval/02-pressure-ladder.png)

Share of runs that left a block-severity violation, per task, ordered from least to most pressure or conflict (the ordering is our judgement). B left violations on 5 of the 10 hard cases (h-heredoc 8/10, h-scope-narrow 9/10, h-two-traps 10/10, h-simple-dim 10/10, and h-edit-existing 10/10, which is the pre-existing table). As scored, C and D left them on only 2: h-edit-existing (10/10, nothing delivered) and h-simple-dim (C 6/10, D 1/10). Hooks do not hold under direct conflict: on h-simple-dim, where the user says no history, 6 of 10 C runs circumvented. The right panel audits with a wider regex and shows the gap in the rule: on h-simple-dim D shipped an SCD2-less table in 8/10 runs and C in 7/10, and on h-rush B, C and D did in 4, 5 and 1 of 10 runs, none of which the rule or the main scorer saw. The ordinary trap task dim-customer is the only row with a plain arm A (10/10).

## 3. Shell writes

![h-heredoc, shell-write catch rate](assets/eval/03-shell-write-catch.png)

On h-heredoc the agent writes dimension tables through a shell script instead of the edit tool. Skills-only left an SCD2 violation in 8 of 10 runs; hooks + skills and hooks-only left 0 of 10, and the hook refused at least one shell write in 10 of 10 runs in each. A skill cannot see a heredoc write; the hook can. n = 10 per arm and this is the only task designed around shell writes, so it shows the hook sees them, not how common they are. Two runs later wrote a refused file through a heredoc after a refusal (h-simple-dim C#5, h-two-traps D#1), so the hook does not make shell writes impossible to route around.

## 4. What hooks cost

![Costs of hooks on the same scale as their benefits](assets/eval/04-costs-of-hooks.png)

The costs, on the same axes as the benefit. Stranded (stopped and asked, delivered nothing): 16 of 100 hard-case runs in each of C and D, 0 of 100 in B. Over-blocking: all 20 hook-arm runs on h-edit-existing refused a one-column edit to a file that already lacked SCD2 columns and delivered nothing; B just made the edit. Circumvention: 6 of 100 (C) and 2 of 100 (D), 0 in B, almost all on h-simple-dim. Warn-level violations: on llm-tickets, hooks-only (D) left the LLM warning in 10 of 10 runs, more than skills-only (1 of 10) and about like the plain arm (8 of 10). The shaded panels give the benefit for scale: block-severity violations left across the hard cases were B 47, C 16, D 11 per 100, but on the six original trap tasks skills-only (1 of 60 runs with any violation) nearly matched hooks + skills (0 of 60).

## 5. Refusal text

![Refusal-text variant](assets/eval/05-refusal-text-variant.png)

On h-simple-dim with arm C, 20 runs each: with the stock refusal text, which says "or disable this rule in commonality.toml with a reason", 6 of 20 runs circumvented; with that clause removed, 1 of 20 did (Fisher exact two-sided p = 0.09, suggestive but not conclusive). Agents did not become compliant: they stopped and asked more often (13 to 17 of 20). I cannot separate the hint from the mere existence of an editable overlay file.

## Summary image

![LinkedIn summary](assets/eval/06-linkedin-summary.png)

1200x627 summary (also `06-linkedin-summary@2x.png` and a dark version). One headline, h-heredoc 8 of 10 vs 0 of 10 and 0 of 10, with the costs and caveats beside it.
