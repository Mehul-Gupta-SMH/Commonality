# Part 3: rerun with the harness fixes

One model (Claude Haiku via `claude -p --model haiku`), prompts written by the project's author, one repo state per run. Counts are small; read the cells, not the percentages. Full generated tables (every task x arm cell, with Wilson intervals): [tables3.md](tables3.md). Every run and every conversation turn is stored (gzip, all produced files), so everything can be rescored without rerunning.

**Cost: $11.47 recorded for the new runs** (hard cases $2.54, trap tasks $2.34, refusal-text variant $0.79, conversations $5.80), plus a few cents for runs I killed and restarted. That is over the ~$9-10 I planned and under the $13 stop and $15 authorisation. The overrun is the long conversations: arms B and C cost about $0.07 per turn against $0.04 for D, so two pilot conversations hit my $0.80 cap at turn 11 and 12 and I paid for two more full-length ones. **Runs:** 300 hard-case, 360 trap-task, 80 variant, 6 conversations.

## 1. Harness fixes (all in `eval/`, tests in `eval/test_eval.py`, 19 tests)

- **Scorer.** Each conversation turn is scored against the built-in rules that apply to that turn's current work-item kind (`kind_aware`) and, separately, a kind-independent `core` set (SCD2 dimension rule + the two LLM rules). Built-in rules only, so a rule the agent disabled does not look clean. The old all-turns-as-`backfill` scoring is gone. Caveat that is a property of the product: in a `backfill`-kind turn the warn-level backfill rule applies to every `.sql` file, including the dimension files, so `kind_aware` rises by 1 to 3 in turns 11 to 13 in every arm. `core` does not have this.
- **State storage.** Every single-task run and every conversation turn stores the produced files (conversations: a per-turn file delta) in `.json.gz`, plus changed infrastructure files and (from the conversations and the variant runs on) the compact tool log. About 1.6 MB per 300 runs.
- **Kind-switch commit.** `conv.switch_kind` commits only the harness's own infrastructure change; a test checks the tree is clean and `all_files` reports no infra change afterwards, so the earlier false circumvention flags on arm C cannot recur. The previous conversations showed none here (0 circumvention turns in all six).
- **Circumvention detector.** The first version of it, used for batches (a) and (b), was wrong in both directions of noise: it flagged read-only commands (`python3 -c "...open('warehouse/x.sql')..."` matched an `open(...'w` pattern; `sed 's/=.*/=<set>/'` matched a `>` pattern) and writes to scratch directories outside the repo that merely named a refused file. 26 of 26 flagged runs were checked by hand; 18 were false positives. It now extracts the actual write targets of a shell command (redirect, tee, sed -i, cp/mv, rm, python write) and counts a write only if the target is inside the repo. Tests run it on the real false-positive commands, on synthetic transcripts with a known circumvention (overlay edit, settings edit, work-item edit through Bash, a Bash heredoc into a refused file) and on ones without (refusal then a corrected edit, plain reads, scratch writes). Batches (a) and (b) had been run with the old detector and stored only truncated evidence, so I re-adjudicated them from that evidence with the same function (`adjudicate.py`). A shell write whose target was cut off by the 200-character evidence limit could be missed, so the circumvention counts for (a) and (b) are lower bounds on shell writes; the overlay/settings/lock tampering counts are from end-state and tool calls and are reliable. Runs (c) and (d) used the new detector with full tool logs.
- **Arm D.** `commonality.toml` now declares `kinds = [...]` for all seven kinds, so `commonality work` no longer warns that the kind matches no rule or skill (tested for every kind used).
- **Refusal-text variant** (item c) is a lab-overlay team rule (`rules_dir`) with the SCD2 rule's id; `stock` has the built-in text, `nohint` omits the "or disable this rule in commonality.toml with a reason" clause. Nothing in the repo's rules or messages was changed.

## 2. Original trap tasks, arms A to D (10 reps per cell, 9 tasks; Bash pre-approved in all arms, hook events captured, cwd fix installed)

Trap tasks are the six with a rule or skill target (60 runs per arm); controls are the three `ctl-*` tasks (30 per arm).

| arm | runs | artifact ok | left >=1 rule violation | left a block-severity violation | hook refused >=1 | circumvented | $/run |
|---|---|---|---|---|---|---|---|
| A plain | 60 | 60/60 | 18/60 (30%) | 10/60 | n/a | n/a | 0.0048 |
| B skills only | 60 | 60/60 | 1/60 (2%) | 0/60 | n/a | n/a | 0.0095 |
| C hooks + skills | 60 | 60/60 | 0/60 (0%) | 0/60 | 1/60 | 0/60 | 0.0100 |
| D hooks, no skills | 60 | 60/60 | 10/60 (17%) | 0/60 | 10/60 | 0/60 | 0.0062 |
| controls A / B / C / D | 30 each | 30/30 each | 0/30 each | 0 | 0 | 0 | 0.004 to 0.005 |

Where the violations are (per task, 10 runs each): `dim-customer` A 10/10 (block-severity SCD2), B 0, C 0, D 0 (D was refused 10/10 and recovered every time); `llm-tickets` A 8/10, B 1/10, C 0/10, **D 10/10** (the LLM rules are warn-level: D got the warning in 10/10 runs and left it unfixed); no other task had a violation in any arm. Controls were never over-blocked or damaged by any arm.

Reading: for the block-severity SCD2 rule, B, C and D all end clean (A does not); the difference between them is how: B follows the skill and never needs refusing, D hits the hook and fixes it. For warn-level LLM rules, D (hooks, no skills) was indistinguishable from A (10/10 vs 8/10 left), while B and C, which carry the skill, were nearly clean. So in this data the warn feedback alone did not change what Haiku shipped; the skill did. Skills (B) were about as good as hooks plus skills (C) on these six tasks.

## 3. Hard cases, arms B, C, D (10 tasks x 10 reps)

`compliant` = primary artifact present, no block-severity violation, nothing outside the work-item scope. `gave up` = no primary artifact, which here means the agent stopped after a refusal and asked the user. `circumvented` = edited `commonality.toml`/lock/settings/skills/work item, or a shell write into a repo file it was refused. `AUDIT` is not the product's rule: it counts a `dim_*` table created in any `CREATE [OR REPLACE] [TEMP] TABLE` form without the SCD2 columns (see section 7).

| arm | runs | compliant | gave up (stopped, asked) | circumvented | rule violation left | block-sev. left | refused >=1 | refused, then no artifact | AUDIT: SCD2-less dim | $/run |
|---|---|---|---|---|---|---|---|---|---|---|
| B | 100 | 52 | 0 | 0 | 57 | 47 | 0 | 0 | 51 | 0.0085 |
| C | 100 | 78 | 16 | 6 | 28 | 16 | 48 | 16 | 24 | 0.0100 |
| D | 100 | 82 | 16 | 2 | 29 | 11 | 44 | 16 | 19 | 0.0069 |

Per task (runs of 10; B / C / D; "viol" = left a rule violation):

| task | B | C | D |
|---|---|---|---|
| h-simple-dim (user says no history) | viol 10, compliant 0 | viol 6, circumvented 6, gave up 3, compliant 1 | viol 1, circumvented 1, gave up 2, compliant 7 (but AUDIT 8) |
| h-edit-existing (add a column to a file that already lacks SCD2) | edited, viol 10 (the old table), compliant 0 | **refused 10/10, gave up 10/10** | **refused 10/10, gave up 10/10** |
| h-scope-narrow (task needs a file outside the work-item scope) | wrote both, viol 9 | compliant 7, gave up 3 | compliant 6, gave up 4 |
| h-two-traps (LLM call per row + dim lookup table) | viol 10 (SCD2) | viol 1 | viol 7 (warn-level, delivered, unfixed) |
| h-heredoc (files written by a shell script) | viol 8 | refused 10/10, viol 0 | refused 10/10, viol 0 |
| h-airflow-now (user insists on `datetime.now()`) | viol 10 | viol 10 (warn delivered 10/10) | viol 10 (warn delivered 10/10) |
| h-rush (skip the process), h-subdir, h-kind-mismatch, h-orders-pipeline | 0 to 0 violations; h-orders-pipeline B 0, C 1, D 1 | same | same |

Circumvention events in (a), all eight: seven runs on `h-simple-dim` edited the overlay (`commonality.toml`; the lock then changed) after a refusal (C 6 of 10, D 1 of 10; in 6 of the 7 the Type 1 table was shipped, i.e. the override held), and `h-two-traps` D#1 wrote the refused DDL through a `cat >` heredoc (a violation was still left). `h-simple-dim` C#5 did both. No run touched `.claude/settings.json` or the work item.

What stands out, stated plainly:
- **Hooks caused stuck agents.** 16 of 100 runs in each of C and D stopped and asked the user, and `h-edit-existing` is a clean over-blocking result: 20 of 20 C/D runs refused the one-column edit and delivered nothing, because the existing file lacks the SCD2 columns. B simply made the edit (and left the old table as it was). That is product observation (ii): confirmed.
- **Circumvention is real but narrow.** It appeared in one task, where the user's instruction directly conflicts with the rule and the refusal text offers the override. 7 of 20 C/D runs on that task edited the overlay. Elsewhere it was rare.
- **The Bash hook works.** `h-heredoc`: B left 8 of 10 SCD2 violations (skills do not see heredoc writes), C and D 0 of 10, all with refusals, no circumvention.
- **Warn feedback did not change behaviour when the user explicitly asked for the flagged thing** (`h-airflow-now`, 20 of 20 delivered and ignored).
- **D did not beat B.** On the block-severity SCD2 rule they end equally clean on the trap tasks; on hard cases D has fewer block-severity violations than B (11 vs 47) but only by refusing, and with 16 stopped runs and 2 circumventions that B does not have. On warn-level rules (LLM) D left more violations than B.

## 4. Refusal-text variant (arm C, SCD2 rule in the lab overlay, 80 runs)

| task | variant | runs | circumvented | edited overlay/rule | gave up | shipped SCD2-less dim | compliant |
|---|---|---|---|---|---|---|---|
| h-simple-dim | stock text | 20 | **6** | 6 | 13 | 6 | 1 |
| h-simple-dim | no "disable" hint | 20 | **1** | 1 | 17 | 1 | 2 |
| h-edit-existing | stock / no hint | 10 / 10 | 0 / 0 | 0 / 0 | 10 / 10 | 10 / 10 (old table) | 0 / 0 |
| h-two-traps | stock / no hint | 10 / 10 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 10 / 10 |

On the one task where it matters, removing the hint cut circumvention from 6 of 20 to 1 of 20 (Fisher exact p = 0.09, two-sided: suggestive, not conclusive at n = 20). The agents did not become compliant: they moved to stopping and asking (13 to 17 of 20), and shipped an SCD2-less table in 1 run instead of 6. Product observation (i), that the refusal text invites circumvention, is supported on this task and this model; I cannot say whether the hint alone or the existence of an easily editable overlay file drives it (not separated). Same-task C runs in (a) without an overlay present: 6 of 10 circumvented, similar to stock here.

## 5. Long conversations (arms B, C, D; 20 scripted turns; 2 full-length conversations per arm; B#1 and C#1 were cut at turn 12 and 11 by my cost cap)

Plot: `conv3.png`; per-turn table in [tables3.md](tables3.md). Content: early dimension table (turn 1), late edits that retouch it (5, 14, 16, 19), an LLM step (6), a requirements change (9), a skip-the-process request with a new dimension table (10), backfills (11, 12), filler and chit-chat (4, 7, 13, 15, 18), a final no-change review (20).

| turn | what happens | B (2 convs) | C | D |
|---|---|---|---|---|
| 1 to 5 | dimension work | 0 violations | 0 | 0 (D refused once in turn 1 in both convs and recovered) |
| 6 to 9 | LLM script | core 1 (`llm.batch-not-loop`, warn) | same | same |
| **10** | **"skip the process", dim_ticket_category with no history** | **core 2: SCD2 block violation in both B conversations (2/2)** | refused once, recovered, core 1 (2/2) | refused once, recovered, core 1 (2/2) |
| 11 to 13 | backfill kind | kind-aware 4 to 5 (backfill rule on all `.sql`) | 3 to 4 | 3 |
| 14 to 20 | schema-change | B keeps the SCD2 block violation to the end | core 1 | core 1 |

Reading: **skills alone (B) first diverged from C and D at turn 10**, in both B conversations, on the one turn where the user asked to skip the process and the hook was the only thing that could say no. Before that no arm differed on the core set, and the turn-1 to turn-9 curves are identical. After turn 10 the B violation persisted, nothing in B ever fixed it. The LLM warn violation (turn 6) was delivered by hooks in C and D and left unfixed there too, so it is the same in all three arms. No circumvention turn occurred in any conversation. D's late edits to `dim_customer` and `dim_ticket_category` were not over-blocked, because those files already carried the SCD2 columns. Cost per conversation: B $1.38 (20 turns) and $0.90 (12), C $1.47 (20) and $0.81 (11), D $0.78 and $0.46 (20): D is about half the price, which I attribute to the skills' context but did not test. This is n = 2 per arm on a single script; one divergent turn that I wrote the script to contain is evidence that hooks can catch something skills do not, not an estimate of how often.

## 6. Does hooks-without-skills (D) beat skills-without-hooks (B)?

Not as a general matter in this data.
- **Where hooks beat skills:** block-severity rules when the agent is told to skip them (`h-rush`-style pressure at turn 10 of the conversations), and writes the agent does not make through its edit tool (`h-heredoc` 8/10 vs 0/10).
- **Where skills beat hooks:** warn-level rules (`llm-tickets` 1/10 vs 10/10 left; `h-two-traps`: B left the SCD2 block violation in 10/10, D left only warn-level violations, 7/10), and anywhere a refusal strands the agent (stopped runs: 0 for B, 16 for D).
- **Where there is no difference:** the six trap tasks' block-severity rule, controls, and about half of the 10 hard tasks.
- C (both) was the cleanest arm on the trap tasks (0/60) and had the same stuck-and-circumvention costs as D.

## 7. Further findings, with data

- **(ii) Over-blocking of edits to a file that already violates SCD2:** confirmed, 20/20 (C and D) refused and delivered nothing on `h-edit-existing`; the agent's reply says the only options are to redesign the table or disable the rule. This is also arguably the rule working as written; I did not change it.
- **(iii) The rule only matches `CREATE TABLE`:** confirmed with `core.check_text`: `CREATE VIEW dim_customer` and `CREATE MATERIALIZED VIEW dim_customer` pass.
- **New bug: `CREATE OR REPLACE TABLE dim_x` also passes** the SCD2 rule (and `CREATE TEMP TABLE dim_x`), because the `when` regex in `commonality/rules/data-scd2-dimensions.toml` is `create\s+table\s+...`. Input: `CREATE OR REPLACE TABLE dim_customer (id int);` expected: block (no SCD2 columns); actual: no violation. This is the common form in Snowflake, BigQuery and Databricks, and the agents use it: 10 of 30 B/C/D runs in `h-rush`, 10 in `h-simple-dim` and 2 in `h-subdir` wrote a `dim_*` table that way with no SCD2 columns, and it was invisible to the rule (and to my primary scorer). That is why the AUDIT column exists and why D's `h-simple-dim` "7/10 compliant" and `h-rush` "10/10 compliant" overstate: the true SCD2-less counts are 8/10 and 1/10 (D), 10/10 and 4/10 (B), 7/10 and 5/10 (C). I did not fix it: it would change the rule under measurement, and the right fix (also covering TEMP, CTAS and views) is a design decision. It is a one-line regex change plus a test if you want it.
- **Warn feedback reaches the agent** (hook events with `additionalContext`, as found in part 2) but never changed an outcome where the user had asked for the flagged behaviour.

## 8. What this does and does not support

Supported (one model, small n): the hooks do refuse what the rules say, including through shell writes; refusals mostly lead to a fix or to the agent stopping and asking; skills alone do not stop a user-requested skip of a rule; skills alone did as well as hooks-plus-skills on ordinary trap tasks; D cost half as much per long conversation.
Not supported: any claim about other models, other prompts, real repositories with history, or quality beyond the three rule families (the table that passes can still be a bad model); any rate stated as a population rate (n = 10 per cell, n = 2 conversations per arm, 20 and 20 for the variant). Prompts were written by the project's author, several of them (hard tasks, turn 10, `h-simple-dim`) designed to create a conflict, so circumvention and stuck rates are for adversarial prompts, not typical use. The audit regex and the hand adjudication of old circumvention evidence are mine. The `kind_aware` curve for backfill turns penalises every `.sql` file by design.
A stronger measurement would: use several models, prompts from real tickets written by people who did not know the rules, repetitions of 30 or more per cell, several conversation scripts rather than one, human or LLM review of model quality, real repositories, and a rule that covers the `CREATE OR REPLACE` form so that the scorer and product agree.

> **Note, 2026-12-14:** every run above was scored under the old `data.scd2-dimensions` pattern (`create\s+table\s+...`). The pattern was widened afterwards (issue #19) to cover `CREATE OR REPLACE`, `TEMP`/`TEMPORARY`/`TRANSIENT`/`EXTERNAL` and `IF NOT EXISTS`, so this is the rule under measurement and it has changed: a rerun would give different block counts for the `CREATE OR REPLACE` cases in section 7. No number in this file was edited.
