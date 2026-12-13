# eval: does commonality change what an agent produces?

A small, rerunnable harness for [issue #10](https://github.com/Mehul-Gupta-SMH/Commonality/issues/10). Results and their reading are in [results/results.md](results/results.md). This is a first measurement, not a benchmark.

## Run it

Needs `claude` (Claude Code, logged in), Python 3.11+, and a venv with commonality installed (it is used for arms B and C and by the scorer).

```bash
python3 -m venv /tmp/cvenv && /tmp/cvenv/bin/pip install .      # from the repo root
python3 eval/run.py --arms A,B,C --reps 5 --budget 4.0          # resumable: finished runs are skipped
python3 eval/report.py                                          # tables -> results/tables.md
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
