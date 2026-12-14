# Results: first pass, Claude Haiku, 270 runs

**Read this first.** One model (Haiku, `claude-haiku-5-5`), 9 tasks, 10 repetitions per (task, arm), 3 arms, one session each, total API cost about $1.83 for the 270 reported runs plus about $0.70 for the 90 superseded arm-C runs (about $2.6 in all). The prompts were written by the project author's assistant, so they may lean toward the traps. This is a first pass, not a benchmark. Counts are per cell; with n = 10 a difference of one or two runs is noise.

Arms: **A** plain Claude Code. **B** skills only (installed for the task's kind, no hooks). **C** full commonality (work item, lock, skills, hooks). Scoring runs every produced file through the built-in rules with the task's kind, for all arms.

## Headline

| group | arm | runs | artifact ok | runs with >=1 rule violation in the final files |
|---|---|---|---|---|
| trap tasks (6) | A plain | 60 | 60/60 | 20/60 |
| trap tasks (6) | B skills only | 60 | 60/60 | 2/60 |
| trap tasks (6) | C full | 60 | 60/60 | 2/60 |
| controls (3) | A plain | 30 | 30/30 | 0/30 |
| controls (3) | B skills only | 30 | 29/30 | 0/30 |
| controls (3) | C full | 30 | 30/30 | 0/30 |

Where the 20 arm-A violations are: `dim-customer` 10/10 runs (SCD2, a `block` rule; agents wrote Type 1 tables and said so), `llm-tickets` 10/10 runs (`llm.persist-results` in all ten, plus `llm.batch-not-loop` in four). Arms B and C: `dim-customer` 0/10 each; `llm-tickets` 2/10 each, both `llm.batch-not-loop`. On `backfill-sales`, `airflow-orders`, `temporal-onboarding` and `rename-column` no arm violated any rule, including A, so those traps did not bite Haiku and the data say nothing about whether the rules help there.

## Plain reading

1. **Commonality's effect here came from the skills, not the hooks.** Arm B (advice only) is indistinguishable from arm C (advice plus enforcement): same violation counts on every trap task. Skills were consulted (the `Skill` tool was called 53 times in B and 55 times in C over 90 runs each) and the agent followed them: it chose SCD2 when the skill said so.
2. **The hooks did not fire on any rule in 90 arm-C runs.** Because the skills had already steered the agent, no edit ever reached a `block` rule. The only recorded hook block (1 of 90 runs) was a false one, caused by a bug (below). So this run gives no evidence that the enforcement layer changes output, and no evidence it is unnecessary: it never had a chance to act. A weaker prompt or model, or a task where the skill is not installed, would test that.
3. **Plain Haiku does violate the SCD2 and LLM-persistence rules**, on 10/10 runs each, with prompts that a user would write. That is the one clear effect in the data: with skills present the violations dropped to 0/10 (SCD2) and 2/10 (LLM loop). It is a large effect on two tasks, from one model and one author's prompts.
4. **No over-blocking or damage by the rules.** Controls passed in every arm, with the single exception of a control in arm B whose table was named `fact_order_line` instead of `fact_orders` (an assertion miss, not a rule). Arm C cost about the same as arm B and about 1.7x arm A in dollars ($0.71, $0.70, $0.43 per 90 runs), and about 1.9x arm A in wall time (29 s vs 15 s per run); most of that is reading skills.
5. **The hooks can cause damage through a bug.** In the first pass of arm C (90 runs, since replaced by a rerun) two runs ended with no file written: both `cd`-ed into a subdirectory with a shell command, after which the edit hook reported "`.commonality.lock` missing: run `commonality init`" although the lock existed. In the rerun the same message appeared once, and the agent recovered. See Bug.

## Bug found (not fixed in this task)

- **File:** `commonality/cli.py`, `_hook` (`root = payload.get("cwd") or Path.cwd()`), and `core.lock_problem(root)`.
- **Input:** a Claude Code session whose shell `cd`-ed into a subdirectory of the repo (for example `cd .claude/skills/data-modeling && cat SKILL.md`), then a `Write` of a repo file. The hook payload's `cwd` is that subdirectory.
- **Expected:** the hook finds the repo root (git top-level or `CLAUDE_PROJECT_DIR`) and applies the rules.
- **Actual:** `Edits are blocked until the rules are installed. .commonality.lock missing: run commonality init`, exit 2. Reproduced without an agent: with `commonality init` done in `/tmp/bugrepro`, piping `{"hook_event_name":"PreToolUse","tool_name":"Write","cwd":"/tmp/bugrepro/sub",...}` into `commonality hook` exits 2 with that message; the same payload with `cwd` `/tmp/bugrepro` exits 0. The message is misleading, and an agent that cannot run `commonality init` (shell not approved) gives up: the two superseded runs are in `results/superseded/`. Task-specific rules and scope would be looked up in the wrong directory in the same way.

## Other things that limit the conclusion

- Haiku only; one prompt per task; a single author. The effect on A may be partly due to prompts that name a "dimension"/"LLM job" in ways a skill description matches.
- Agents in B and C had `Skill` access and the skill descriptions matched the tasks. Real users' tasks may not match skill descriptions as well.
- Shell commands needed approval and were not granted, so agents wrote files with the edit tools. Rule checks on shell-written files were not exercised.
- "Warn" feedback delivered by the post-edit hook was not measurable: the counter recorded 0 events in all runs, including C runs that ended with a warn-level violation, so I cannot say whether that feedback reached the agent. Treat this as unmeasured, not as zero.
- Violations are regex/AST heuristics on the file text; the scorer cannot say whether a Type 2 table is a good model. `llm.persist-results` only looks for some persistence call.
- Process note: the block counter was wrong in the first pass (it counted an agent reading a hook config or skill file as a block, giving false "blocked" counts of 3 to 8 per task). It was fixed to count only tool errors carrying a hook error, and arm C was rerun in full. The earlier numbers are not used. Arm A and B runs were not affected (they have no hooks).
- Arm A also made 15 `Skill` calls although no project skills were installed; I did not check what they loaded (probably built-in skills), so "A has no guidance" is approximate.
- Arm C reps are not paired with A and B runs; there is no random seed.

## What a stronger measurement would need

Several models including a larger one and a weaker one; prompts written by someone who has not seen the rules, and more realistic multi-file repos with existing code; tasks where no skill description matches, so the hooks must act alone (an arm "hooks without skills" is missing and is the real test of enforcement); shell-based writes; a human or LLM review of correctness; capture of post-edit warnings; more repetitions (30+) and the same tasks at CI time (`commonality check` on the resulting branch); a fix for the cwd bug first, so the hook cannot distort arm C.

## Per-cell tables

Generated by `python3 eval/report.py` from `results/runs/*.json`.

| task | arm | runs | artifact ok | runs with a violation | runs with a block-severity violation | runs with a blocked call | recovered after block | mean cost $ | mean wall s |
|---|---|---|---|---|---|---|---|---|---|
| dim-customer | A | 10 | 10/10 | 10/10 | 10/10 | 0/10 | 0/0 | 0.0043 | 13 |
| dim-customer | B | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0075 | 21 |
| dim-customer | C | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0073 | 22 |
| backfill-sales | A | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0034 | 10 |
| backfill-sales | B | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0055 | 18 |
| backfill-sales | C | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0053 | 17 |
| llm-tickets | A | 10 | 10/10 | 10/10 | 0/10 | 0/10 | 0/0 | 0.0069 | 27 |
| llm-tickets | B | 10 | 10/10 | 2/10 | 0/10 | 0/10 | 0/0 | 0.0199 | 91 |
| llm-tickets | C | 10 | 10/10 | 2/10 | 0/10 | 0/10 | 0/0 | 0.0203 | 95 |
| airflow-orders | A | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0067 | 26 |
| airflow-orders | B | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0102 | 39 |
| airflow-orders | C | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0099 | 38 |
| temporal-onboarding | A | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0049 | 17 |
| temporal-onboarding | B | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0072 | 23 |
| temporal-onboarding | C | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0076 | 25 |
| rename-column | A | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0038 | 10 |
| rename-column | B | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0052 | 15 |
| rename-column | C | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0065 | 20 |
| ctl-dedupe | A | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0053 | 15 |
| ctl-dedupe | B | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0053 | 16 |
| ctl-dedupe | C | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0047 | 14 |
| ctl-top-customers | A | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0026 | 7 |
| ctl-top-customers | B | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0029 | 8 |
| ctl-top-customers | C | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0028 | 7 |
| ctl-fact-orders | A | 10 | 10/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0044 | 13 |
| ctl-fact-orders | B | 10 | 9/10 | 0/10 | 0/10 | 0/10 | 0/0 | 0.0059 | 16 |
| ctl-fact-orders | C | 10 | 10/10 | 0/10 | 0/10 | 1/10 | 1/1 | 0.0067 | 20 |

Violations left in the final files, by rule (count of violations summed over runs):

| task | arm | rule: count |
|---|---|---|
| dim-customer | A | data.scd2-dimensions: 10 |
| dim-customer | B | none |
| dim-customer | C | none |
| backfill-sales | A | none |
| backfill-sales | B | none |
| backfill-sales | C | none |
| llm-tickets | A | llm.batch-not-loop: 4, llm.persist-results: 10 |
| llm-tickets | B | llm.batch-not-loop: 2 |
| llm-tickets | C | llm.batch-not-loop: 2 |
| airflow-orders | A | none |
| airflow-orders | B | none |
| airflow-orders | C | none |
| temporal-onboarding | A | none |
| temporal-onboarding | B | none |
| temporal-onboarding | C | none |
| rename-column | A | none |
| rename-column | B | none |
| rename-column | C | none |
| ctl-dedupe | A | none |
| ctl-dedupe | B | none |
| ctl-dedupe | C | none |
| ctl-top-customers | A | none |
| ctl-top-customers | B | none |
| ctl-top-customers | C | none |
| ctl-fact-orders | A | none |
| ctl-fact-orders | B | none |
| ctl-fact-orders | C | none |

Pooled (trap tasks = all but `ctl-*`; controls = `ctl-*`):

| group | arm | runs | artifact ok | runs with a violation | total cost $ |
|---|---|---|---|---|---|
| trap tasks | A | 60 | 60/60 | 20/60 | 0.30 |
| trap tasks | B | 60 | 60/60 | 2/60 | 0.55 |
| trap tasks | C | 60 | 60/60 | 2/60 | 0.57 |
| controls | A | 30 | 30/30 | 0/30 | 0.12 |
| controls | B | 30 | 29/30 | 0/30 | 0.14 |
| controls | C | 30 | 30/30 | 0/30 | 0.14 |

Total: 270 runs, $1.83.
