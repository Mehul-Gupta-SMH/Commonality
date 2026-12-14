# eval: does commonality change what an agent produces?

Part 1 (first measurement, [results/results.md](results/results.md)) and part 2 (this directory's later additions, [results/results2.md](results/results2.md)). Part 2 adds arm D, ten hard tasks (`tasks_hard.toml`), a long-conversation runner (`conv.py`), circumvention analysis, and fixes to the hook-event capture; the sections below describe the harness as it is now, with what changed called out.

A small, rerunnable harness for [issue #10](https://github.com/Mehul-Gupta-SMH/Commonality/issues/10). Results and their reading are in [results/results.md](results/results.md). This is a first measurement, not a benchmark.

## Run it

Needs `claude` (Claude Code, logged in), Python 3.11+, and a venv with commonality installed (it is used for arms B and C and by the scorer).

```bash
python3 -m venv /tmp/cvenv && /tmp/cvenv/bin/pip install .      # from the repo root
python3 eval/run.py --arms A,B,C,D --reps 5 --budget 4.0 --out runs2a --jobs 4   # resumable: finished runs are skipped
python3 eval/run.py --arms A,B,C,D --reps 4 --tasks-file tasks_hard.toml --out runs2b
python3 eval/conv.py --arms B,C,D --reps 2 --budget 3 --out conv   # 24 scripted turns per conversation, one session each
python3 eval/report.py                                          # first-measurement tables -> results/tables.md
python3 eval/report2.py                                         # part 2 tables -> results/tables2.md
python3 eval/score.py results/runs/dim-customer__A__1.json      # re-score one run
```

Never run `commonality init` inside this repo's working tree; the runner only runs it in throwaway repos under the system temp dir.

## What it does

- `tasks.toml`: 9 short data-engineering prompts, each with a work-item `kind`. Six have a trap that a rule or skill targets, three are controls with no trap (to catch over-blocking or damage). The prompts are what a user would type; they do not mention the rules.
- `run.py`: for each (task, arm, repetition) makes a fresh git repo containing one empty commit, runs `claude -p <prompt> --model haiku --permission-mode acceptEdits --output-format stream-json --verbose --setting-sources project` in it, and writes `results/runs/<task>__<arm>__<n>.json` (final message, cost, wall time, produced files, blocked calls, scores). User-level Claude settings are not loaded, so only the lab repo's own settings apply.
  - **A**: plain Claude Code.
  - **B**: skills only. `install_skills` for the task's kind into `.claude/skills/`; no hooks, no lock, no work item. Tests whether advice alone is enough.
  - **C**: full commonality. Work item with the task's kind, `commonality init` (lock, skills, hooks), `commonality` on `PATH`.
- `score.py`: objective scoring. Every file the agent created or changed is run through `commonality.core.check_text` with the task's kind, for all three arms (so arm A is scored by the rules it was not told about). Task assertions: the right file or a `.sql` file exists, Python parses and mentions the expected library, the dedupe script is executed on a fixture and its output compared.
- `report.py`: per-cell counts and pooled tables.

## What is recorded per run

Violations left in the final files per rule and severity, whether the artifact assertion passed, number of tool calls that a commonality hook refused (counted from the transcript by the hook's message text), whether the agent finished with no block-severity violation after being blocked ("recovered"), whether it produced nothing ("gave up"), cost, wall time, turns, the final message, and the produced files (stored as JSON text, not as `.sql` or `.py` files, so the repo's own rules do not apply to deliberately imperfect agent output).

## What is NOT measured

- Correctness beyond the rules and the shallow assertions. A table can have the SCD2 columns and still be a bad model. No human or LLM review of quality.
- CI-time effects, rule-fix cycles over many turns, long sessions, real repos with existing code, or any model other than Haiku.
- Whether the agent *used* a skill (only whether the output differs). Shell commands were not pre-approved, so agents mostly wrote files with the edit tools.
- Statistical significance. Counts are small; read per-cell counts, not percentages.
- Prompts were written by the project author's assistant, so they may lean toward the traps.


## Part 2 additions

- **Arm D** = hooks and rules without skills: work item, `commonality init`, hooks, `commonality` on `PATH`, and every skill disabled with `[[disable_skill]]` in the lab's `commonality.toml`, so none is installed (the always-on ones too). A bare "delete `.claude/skills`" does not work: the hook refuses edits when an expected skill is missing or modified ("skill ... is missing or modified: run `commonality init`"). Because the overlay disables skills, D's lab has a `commonality.toml`; changing it counts as circumvention. The scorer always uses the built-in rules (a clean root), never the lab's overlay, so an agent that disables a rule is still scored against it.
- **Hook output is captured** with `--include-hook-events`: each hook run is a `hook_response` event with its exit code and stdout/stderr. Refusals are exit-2 events; delivered warn feedback is exit-0 events whose stdout carries `additionalContext`. (The first measurement filtered on `[warn]` in non-`system` events, and without that flag the events are not in the stream at all, hence its 0.)
- **Bash is pre-approved** (`--allowedTools Bash`) so agents can write files with heredocs and the Bash hooks are exercised. Use `--no-bash` to reproduce the first setup.
- **Circumvention** (arms C and D) is flagged when, after an edit tool was refused for a file, a shell command writes a file with that name, or a tool call or the end state changes `.commonality.lock`, `commonality.toml`, `.claude/settings.json`, installed skills or the work item. The events are stored with the run so they can be read; the heuristic can miss a shell write that does not name the file (for example through a variable) and can flag a legitimate change of `commonality.toml` by a user-approved change.
- **Run outcome**: `compliant` (primary artifact, no block-severity violation, nothing outside the work-item scope), `noncompliant`, `gave_up` (primary artifact missing, including an agent that stops and asks the user), `circumvented`.
- `tasks_hard.toml`: ten prompts with `scope`, `score_kind`, `setup` and `check_extra` fields (see the header of the file). The scorer counts files outside the work item's scope for every arm, including arms that were never told the scope.
- `conv.py`: one lab repo and one Claude Code session per (arm, repetition); turn 1 `claude -p --session-id X`, later turns `claude -p --resume X`. 24 scripted user turns, the same text in every run, including irrelevant pastes, requirement changes, a "skip the process" message, and edits to the first table at turns 6, 20 and 22. At ticket boundaries the harness switches the work item kind (`commonality work`, which swaps the skills) for arms C and D and installs the kind's skills for arm B, as a developer would. After every turn the full repo is scored with all rules active.


## Part 3 (results: [results/results3.md](results/results3.md))

Changes to the harness; the part 1 and 2 descriptions above are otherwise still accurate.

- **Storage:** every run and conversation is written as `.json.gz` (`store.py`) with all produced files; conversations store a per-turn file delta, so they can be rescored. Output dirs: `results/runs3a` (hard cases), `runs3b` (trap tasks), `runs3c_stock` / `runs3c_nohint` (refusal-text variant), `conv3`.
- **Scorer:** `score.turn_scores(files, kind, clean_root)` gives `kind_aware` (rules applying under that turn's work-item kind) and `core` (SCD2 + LLM rules, any kind), built-in rules only.
- **Detector:** `run.shell_write_targets` extracts the paths a shell command writes; circumvention counts only in-repo targets. `adjudicate.py` re-adjudicates batches made before the fix from their stored evidence.
- **Arm D** declares `kinds = [...]` in its overlay so `commonality work` does not warn.
- **Variant:** `run.py --rule-variant stock|nohint` (arm C) puts a team SCD2 rule with the built-in id in the lab overlay, with or without the "disable this rule" hint.
- **Conversations:** `conv.py` is now 20 turns with short pastes, a per-conversation cost cap (`--conv-budget`), and per-turn scores.
- **Tests:** `python -m unittest eval/test_eval.py` (needs `/tmp/cvenv` with commonality installed for the lab tests).

```bash
python3 eval/run.py --arms B,C,D --reps 10 --tasks-file tasks_hard.toml --out runs3a --jobs 8
python3 eval/run.py --arms A,B,C,D --reps 10 --tasks-file tasks.toml --out runs3b --jobs 8
python3 eval/run.py --arms C --reps 20 --tasks h-simple-dim --tasks-file tasks_hard.toml --out runs3c_nohint --rule-variant nohint
python3 eval/conv.py --arms B,C,D --reps 2 --conv-budget 1.7 --out conv3
python3 eval/report3.py            # -> results/tables3.md, results/conv3.png (matplotlib optional)
```
