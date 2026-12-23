<p align="center">
  <img src="docs/assets/banner.svg" alt="commonality: engineering rules for AI coding agents, enforced, not suggested" width="100%">
</p>

<p align="center">
  <a href="https://github.com/Mehul-Gupta-SMH/Commonality/actions/workflows/commonality.yml"><img src="https://github.com/Mehul-Gupta-SMH/Commonality/actions/workflows/commonality.yml/badge.svg?branch=main" alt="CI status"></a>
  <img src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-3776AB?logo=python&logoColor=white" alt="Python 3.11, 3.12, 3.13 (the CI matrix)">
  <img src="https://img.shields.io/badge/tested%20with-Claude%20Code-D97757" alt="Tested with Claude Code">
  <a href="eval/results/results4.md"><img src="https://img.shields.io/badge/eval-Haiku%20%C2%B7%20Sonnet%20%C2%B7%20Opus-4c1" alt="Evaluated on Haiku, Sonnet and Opus"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-blue" alt="License: Apache-2.0"></a>
  <a href="https://www.bestpractices.dev/projects/18165"><img src="https://www.bestpractices.dev/projects/18165/badge" alt="OpenSSF Best Practices"></a>
</p>

# Commonality

<p align="center">
  <img src="docs/assets/demo.svg" alt="Animated terminal recording in four scenes: a work item picks the rules; an agent write of dim_customer.sql without SCD2 columns is refused before the file exists and the agent then adds them; a shell heredoc that writes a rule-breaking file is flagged after it runs; commonality check exits 1 in CI." width="100%">
</p>

<sub>Recorded from real runs, not mocked. Scene 2 is a live `claude -p` run with a small model (haiku, about a cent); scene 3 replays the hook payloads through `commonality hook` around a real shell heredoc; scene 4 is the real `commonality check`. Long agent replies are trimmed (omitted lines marked `[...]`) and lab paths shortened. Raw transcript: [demo-transcript.txt](docs/assets/demo-transcript.txt). [Still frame](docs/assets/demo-poster.png).</sub>

*The wiki says dimension tables keep history. The agent never read the wiki.*

You know the rule. "Dimensions keep history." It is in the wiki, in `AGENTS.md`, in the onboarding doc. Nobody reads them. The agent reads them, agrees, and writes `CREATE TABLE dim_customer (id INT, name TEXT)`.

Commonality is the colleague who reads the diff before you do. A rule is a small TOML file. A hook refuses the edit. CI refuses the merge. The agent is told why, in words it can act on.

Engineering rules for data and LLM work, **enforced**, not suggested.

## Before / after

You ask an agent for a customer dimension.

**Without Commonality:** it writes `dim_customer (id, name)`. It works. It overwrites history on the first update. You find out in a quarter-end report.

**With Commonality:** the write never lands.

```
Edit not applied; it would break a blocking rule:
customer.sql: [block] data.scd2-dimensions: Dimension tables default to SCD Type 2:
add effective_from, effective_to and is_current. If history is not wanted, stop and
ask the user: turning this rule off is a decision for a person, not for the agent.
(3 of 3 required patterns missing)
```

The agent reads that, tells you which rule fired and stops to ask. The recording above was made with the earlier message, which also said "or disable this rule in commonality.toml with a reason"; the agent took that route on its own in some runs, so the built-in message no longer offers it (see [Limits](#limits) and [Who may turn a rule off](#who-may-turn-a-rule-off)).

## How it works

Three layers, one rule set.

1. **Gate.** A `PreToolUse` hook blocks edits until the rules are installed and current. It also works out the file as it would be after a `Write`, `Edit` or `MultiEdit`, and refuses the edit if it adds a `block` violation (see [A file that already violates a rule](#a-file-that-already-violates-a-rule)). If `commonality` is missing where the agent runs, the hook blocks with an install message. It does not quietly do nothing.
2. **Check.** A `PostToolUse` hook runs the rules on what was edited. `block` rules stop the agent. `warn` rules are handed to it as context. A shell command can write any file without the edit hooks seeing it, so a `Bash` hook pair records which files git sees as changed before the command and checks the ones it touched afterwards, against the rules and the work item's scope. It does not parse the command. The same comparison runs around every other tool that may write files (MCP tools, subagents), through a second hook entry that skips the edit tools, `Bash` and read-only tools (`Read`, `Glob`, `Grep`, `LS`, `NotebookRead`, `WebFetch`, `WebSearch`, `TodoWrite`), and after a tool call that failed (`PostToolUseFailure`). A `ConfigChange` hook also looks at Claude Code settings changed during a session, and refuses to apply one that would switch the hooks off (see [Who may turn a rule off](#who-may-turn-a-rule-off)). Run `commonality init` again to add these to an existing install.
3. **Backstop.** `commonality check` in CI runs every rule over the repo and fails on a violation, a stale lock, a tampered skill, or a change outside the work item's scope.

Hooks are a guardrail. CI is the wall. Keep both.

## Evidence

We measured it once, on one model, and the result is mixed. Skills carry most of the effect on ordinary tasks. Hooks matter under pressure and for shell writes, and they cost something. Numbers and caveats are in [eval/results/results3.md](eval/results/results3.md); every chart has a caption in [docs/eval-charts.md](docs/eval-charts.md), which also holds the pressure ladder (chart 2) and the refusal-text variant (chart 5).

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/eval/06-linkedin-summary-dark.png">
    <img src="docs/assets/eval/06-linkedin-summary.png" alt="Summary card: on the shell-heredoc task, skills-only left an SCD2 violation in 8 of 10 runs and hooks plus skills and hooks-only left 0 of 10, with the costs of hooks and the caveats shown beside it." width="100%">
  </picture>
</p>

**Where skills-only diverges.** In a scripted 20-turn conversation the three arms were identical until turn 10, when the user says to skip history. Both skills-only conversations then left an SCD2 violation to the end; in the hook arms the write was refused and the agent recovered. That is 2 conversations per arm, on a script written to contain that turn.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/eval/01-conversation-divergence-dark.png">
    <img src="docs/assets/eval/01-conversation-divergence.png" alt="Line chart of block-severity violations left per turn over a 20-turn conversation. Skills-only conversations rise at turn 10 and stay up; hooks plus skills and hooks-only conversations stay at zero." width="100%">
  </picture>
</p>

**Shell writes.** On a task where the agent writes tables through a shell script, skills-only left a violation in 8 of 10 runs and both hook arms in 0 of 10. A skill cannot see a heredoc; the post-run hook can.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/eval/03-shell-write-catch-dark.png">
    <img src="docs/assets/eval/03-shell-write-catch.png" alt="Bar chart for the h-heredoc task: skills-only 8 of 10 runs left an SCD2 violation, hooks plus skills 0 of 10, hooks-only 0 of 10." width="100%">
  </picture>
</p>

**What hooks cost.** Over 100 hard-case runs per arm, 16 of 100 runs in each hook arm stopped and asked (0 in skills-only), all 20 hook-arm runs refused a one-column edit to an existing non-compliant file, and 6 (hooks + skills) and 2 (hooks-only) of 100 runs circumvented, against none for skills-only. Hooks-only also left more warn-level violations.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/eval/04-costs-of-hooks-dark.png">
    <img src="docs/assets/eval/04-costs-of-hooks.png" alt="Chart of the costs of hooks next to their benefit: stranded runs 16 of 100 in each hook arm, over-blocking 20 of 20 on the edit-existing task, circumvention 6 and 2 of 100, against block-severity violations left of 47, 16 and 11 per 100 for skills-only, hooks plus skills and hooks-only." width="100%">
  </picture>
</p>

What this does and does not show:

- **Does:** on the six ordinary trap tasks, skills-only (1 of 60 runs with a violation) was close to hooks plus skills (0 of 60), so skills did most of the work there.
- **Does:** hooks reduced block-severity violations under pressure and caught shell writes that skills cannot see, at the costs above. They did not hold under direct conflict: on the "no history" task 6 of 10 hooks-plus-skills runs edited the overlay to get past the refusal.
- **Does not:** say anything about other models or other people's prompts. It is Claude Haiku only, 10 runs per cell (2 conversations per arm), with prompts we wrote, several built to create a conflict.
- **Does not:** reflect the current rule. The numbers were collected before the SCD2 pattern was widened ([#19](https://github.com/Mehul-Gupta-SMH/Commonality/issues/19)), when `CREATE OR REPLACE TABLE` and `CREATE TEMP TABLE` were not matched, which affects the hook arms most.

## Direction

Commonality is being built for data engineering work first. More pieces for it will keep being added. The aim is for it to grow, step by step, into something close to a harness for this work: work items, rules, skills, enforcement and checks in one place. That is a direction, not a claim about what exists today.

**Today:** work items from tickets (`kind`, `scope`); rules for dimension tables, backfills, LLM batch jobs and Airflow / Temporal orchestration; skills for modeling, schema change, SQL review, data quality, ticket updates and handoff; hooks and a CI check that enforce them. Claude Code only.

**Next** (tracked in [#13](https://github.com/Mehul-Gupta-SMH/Commonality/issues/13)): a pre-run check on shell commands ([#15](https://github.com/Mehul-Gupta-SMH/Commonality/issues/15)), a human-only escape hatch ([#17](https://github.com/Mehul-Gupta-SMH/Commonality/issues/17)), a way out of a lockout ([#18](https://github.com/Mehul-Gupta-SMH/Commonality/issues/18)), better rule coverage ([#19](https://github.com/Mehul-Gupta-SMH/Commonality/issues/19), [#20](https://github.com/Mehul-Gupta-SMH/Commonality/issues/20)), shared rule packs, scope from the ticket ([#4](https://github.com/Mehul-Gupta-SMH/Commonality/issues/4)), and a wider measurement of whether any of it changes what agents produce ([#10](https://github.com/Mehul-Gupta-SMH/Commonality/issues/10); a first one is under [Evidence](#evidence)). PolyQL lineage and CommonMemO memory are ideas on the roadmap; neither is built.

## Install

Python 3.11+, standard library only. One optional extra, `pip install commonality[sql]` (or `pip install ".[sql]"` from a clone), adds [sqlglot](https://github.com/tobymao/sqlglot) so the SQL rules can check the real columns of a table; without it they use their regexes, and `commonality check` prints a notice saying so.

```bash
pip install .                  # from a clone
commonality init               # lock, skills, Claude Code hooks
git add .commonality.lock .claude && git commit -m "Install commonality"
```

CI:

```yaml
# .github/workflows/commonality.yml (the check job)
- uses: actions/checkout@v4
  with: { fetch-depth: 0 }          # the scope check diffs against the merge base
- run: pip install .
- run: commonality check --base "origin/${{ github.base_ref }}"
```

This repo's own [workflow](.github/workflows/commonality.yml) is a working example. Install commonality on the base branch first: the pull request that adds `.claude/settings.json` would otherwise fail a scoped check.

## Rules

| id | severity | what it enforces |
|---|---|---|
| `data.scd2-dimensions` | block | A `dim_*` table (`CREATE [OR REPLACE] [TEMP\|TRANSIENT\|EXTERNAL] TABLE [IF NOT EXISTS]`, with a plain, double-quoted, backtick-quoted or bracket-quoted name) has `effective_from`, `effective_to` and `is_current` (SCD Type 2); comments are ignored; views are not checked. With the `sql` extra, each `dim_*` table is also checked on its real columns: the column list of a `CREATE TABLE`, or the select list of a `CREATE TABLE ... AS SELECT` (a `SELECT *` is not judged) |
| `data.backfill-idempotent` | warn | Only for `backfill` work items: SQL is re-runnable (`MERGE`, `ON CONFLICT`, `INSERT OVERWRITE`, or `DELETE` first) |
| `orchestration.airflow-no-toplevel-now` | warn | An Airflow DAG file has no dynamic `start_date` and no clock read at parse time; read the run's data interval inside tasks |
| `orchestration.temporal-deterministic` | warn | A Python `@workflow.defn` class does not call the clock, random, uuid, the network or a blocking sleep; those belong in activities |
| `llm.batch-not-loop` | warn | No single-request LLM call inside a `for` / `while` body; batch or bound the concurrency |
| `llm.persist-results` | warn | A file that calls an LLM persists the results somewhere, so a crash does not lose paid work |

### Write one

```toml
id = "data.scd2-dimensions"
severity = "block"                 # "block" (default) or "warn"
applies_to = ["*.sql"]             # path globs, matched from the right
message = "Dimension tables default to SCD Type 2 ..."   # what the agent reads: make it actionable
when = '(?is)create\s+table\s+[\w."]*dim_'               # optional: only check files matching this
require = ['(?i)\beffective_from\b', '(?i)\bis_current\b']   # all must match
forbid = []                                                  # none may match
kinds = ["backfill"]               # optional: only while the active work item has one of these kinds
strip_comments = true              # optional, for SQL: ignore -- and /* */ comments (string literals and quoted names are kept)
sql = "table-columns"               # optional, needs sqlglot: the tables below must have the columns below
tables = ["*dim_*"]                # table-name globs for the sql matcher
columns = ["effective_from", "effective_to", "is_current"]
```

A rule needs `id`, `message`, `applies_to`, and at least one of `require` / `forbid`. Adding, changing or removing one is a pull request.

**Python AST option.** A rule can also name a built-in matcher, which uses Python's `ast` module instead of the regexes:

```toml
python = "call-in-loop"                       # or "call-at-import", "call-in-decorated-class"
calls = ["*.chat.completions.create"]         # call-name globs; `*` also matches dots
decorator = "*workflow.defn"                  # only for "call-in-decorated-class"
```

Names are resolved through the file's imports, so `from datetime import datetime as dt` then `dt.now()` is `datetime.datetime.now`. If the file does not parse, the rule's `require` / `forbid` regexes run instead, so a broken file is never checked less than before. Rules without `python` work exactly as before, in `rules_dir` too. Three built-in rules use it: `llm.batch-not-loop`, `orchestration.airflow-no-toplevel-now` and `orchestration.temporal-deterministic`. What the matchers still cannot do: follow a call into a helper (a loop that calls `one()` which calls the LLM; a clock read in a function that the DAG file calls at the top level), see through a `lambda`, `map()` or a variable holding the client method, or tell scopes apart when the same name is imported twice. It is Python only.

## Work items

A ticket becomes a small TOML file. The active one decides which rules and skills apply, and what the agent may touch.

```toml
# DE-142.toml
id = "DE-142"
kind = "backfill"                  # selects rules and skills that list this kind
scope = ["warehouse/*"]            # optional: edits outside these globs are blocked
notes = "Re-load fact_sales for 2026-01; must be re-runnable"
```

```bash
commonality work DE-142.toml       # activate: copies to .commonality/work-item.toml, swaps skills
commonality work                   # show the active item
commonality work --clear
```

- `kinds` on a rule: it applies only while the active item has that kind. No `kinds`: always.
- `scope`: the hook blocks edits outside it. Globs use `fnmatch`, so `*` also crosses `/`.
- CI checks scope too: `commonality check --base origin/main` fails if any file changed since the merge base is outside it. The lock, `.commonality/` and `.claude/skills/` are exempt. `.claude/settings.json` is not, so a scoped change cannot edit the hooks.
- Scope is **pinned to the base branch**. If the base already has the same `id`, CI uses that copy: changing `kind` or `scope` on the branch fails the check. To change a scope, merge the change first. A different `id` counts as activating a new ticket and is not pinned.
- **Removing the work item does not lift the pin.** If the base has a work item and the branch has none, CI still applies the base's `kind` and `scope` to the branch's changes, and prints a notice. So a branch that only finishes a ticket (`commonality work --clear`) passes, and so does clearing it along with in-scope changes. If a finished ticket's file is still on the base, unrelated work cannot clear it and change other files in one branch: merge the clearing on its own first. The shell hook holds a command that removes the file to the item as it was before the command.

## Skills

Rules enforce. Skills guide. Commonality installs skills into `.claude/skills/`, chosen by the work item's `kind`. When a skill and a rule disagree, the rule wins.

| Skill | Installed for | What it covers |
|---|---|---|
| `ticket-to-work-item` | always | Turn a ticket (Azure DevOps, Jira) into a work-item file: kind, scope, notes |
| `update-ticket` | always | Post progress and move status on the active ticket (Jira, Azure DevOps): only that ticket, factual, never closes it unasked |
| `handoff-note` | always | What changed, what was verified, what was skipped, risks, next step |
| `backfill-runbook` | `backfill` | Window, re-runnable write, dry run, undo, reconciliation |
| `data-modeling` | `model`, `dimension`, `schema-change` | Grain, fact vs dimension, SCD history, landing / staging / prod and bronze / silver / gold |
| `schema-change` | `schema-change` | Find the readers, expand-migrate-contract, deprecate instead of break |
| `sql-review` | `model`, `dimension`, `schema-change`, `backfill`, `pipeline` | Join fan-out, NULLs, time handling, partition pruning |
| `data-quality-tests` | `model`, `dimension`, `schema-change`, `pipeline` | Grain, keys, integrity, freshness; what blocks and what alerts |
| `orchestration` | `orchestration` | Airflow or Temporal: which to use, re-run safety, timeouts and retries, backfills, DAG and workflow tests |
| `llm-batch-pipeline` | `llm-pipeline` | Batching, idempotent keys, persistence, spend cap, validation |

The lock covers every installed skill. If one is missing or edited, the gate and `commonality check` fail. The agent cannot quietly rewrite its own instructions.

### Add your own

A skill is a folder with a `SKILL.md`. Put yours anywhere except `.claude/skills/`, and point the overlay at it.

```
team-skills/
  airflow-conventions/
    SKILL.md
    references/dag-layout.md        # optional: anything the skill links to
```

```markdown
---
name: airflow-conventions          # must equal the folder name
description: Use when writing or changing an Airflow DAG: naming, retries, SLAs, backfill flags.
---
...
```

```toml
# commonality.toml
skills_dir = "team-skills"

[skills]                            # optional: which kinds install each skill
airflow-conventions = ["pipeline"]  # omitted or [] = always
sql-review = ["model"]              # also narrows or widens a built-in
```

Run `commonality init`, commit `.claude/skills/`. A team skill with a built-in's name replaces it. Skills you installed yourself under other names are never touched.

## Team overlay

`commonality.toml` at the repo root sits on top of the built-ins, so there is nothing to fork.

```toml
rules_dir = "team-rules"           # extra *.toml rules; same id as a built-in replaces it
skills_dir = "team-skills"         # extra skills, as above

[[disable]]
id = "data.scd2-dimensions"
reason = "Type 1 by design: this warehouse keeps no history"   # required

[[disable_skill]]
id = "sql-review"
reason = "We run sqlfluff in CI instead"                       # required

kinds = ["ml-training"]            # work-item kinds of your own that no rule or skill names
strict_kinds = true                # an unknown kind is an error, not a warning
dimension_models = ["models/marts/dim_*.sql"]   # dbt models that are dimensions (see below); off when absent
protect_overlay = true             # the agent may not edit the overlay or team rules (see Who may turn a rule off)
```

**dbt dimension models.** A dbt model is a bare `SELECT`, with no `CREATE TABLE` for the rule to find, so list them: each file matching a glob in `dimension_models` is judged on its output columns, which must include `effective_from`, `effective_to` and `is_current` (the same rule, `data.scd2-dimensions`). This needs the `sql` extra (`pip install commonality[sql]`). Jinja is allowed: comments, tags and a leading `config(...)` are dropped, and any other `{{ ... }}` is read as a placeholder name. A model whose select list is not spelled out (`SELECT *`, or a macro such as `dbt_utils.star(...)` in the list), that does not parse, or that is checked without sqlglot is **not judged**, and `commonality check` prints a `notice:` naming the file and why, so a silent gap does not look like a pass. Globs match from the right, like `applies_to`.

Every exception is auditable: disabling a rule or a skill without a written reason is an error. A skill that was installed before you disabled it is removed by the next `commonality init`.

A work item whose `kind` matches no rule or skill (say `backfil`) gets only the always-on ones, which is easy to miss. `commonality work` and `commonality check` say so, and suggest the nearest known kind. Run `commonality init` after changing rules, skills or the overlay to refresh the lock. Who may change them is your organisation's call; commonality records which set is in force.

## Commands

| Command | What it does |
|---|---|
| `commonality init` | Write `.commonality.lock`, install the skills for the active work item, add the Claude Code hooks. Safe to repeat; upgrades older hook commands in place. |
| `commonality check [--base REF] [paths]` | The CI backstop: rules, lock, skills, and (with `--base`) scope. Exit 1 on a `block` violation. |
| `commonality work [FILE \| --clear]` | Activate, show or clear the work item. Swaps the skills to match its kind. |
| `commonality hook` | Called by the agent harness. Not run by hand. |

A bad rule, skill or overlay prints one line (`commonality: <message>`) and exits 1. Add `--debug` for the traceback. If the rules cannot be loaded while the agent is working, the hook blocks edits with that message rather than skipping the checks (see [If the hooks lock you out](#if-the-hooks-lock-you-out)).

## Limits

Said plainly, because a guardrail you over-trust is worse than none.

- **A shell command is checked after it runs, not before.** This is a deliberate choice for now. The `Bash` hook compares what git sees as changed before and after the command, so a heredoc that writes a rule-breaking file is caught (live run: the agent was told which rule fired and left the file for you). Checking after lets the agent and the harness see their own result, and shows whether and when they catch it. The file is already written by then. A pre-run check on command strings (a small configurable list) is planned: [#15](https://github.com/Mehul-Gupta-SMH/Commonality/issues/15). The check needs a git repository, cannot see writes outside the repo, sees git-ignored files only within limits (below), and adds two process starts to each shell command. CI still backs it up.
- **Database and other external side effects of shell commands are invisible to it.** The post-run check diffs repo files. `psql -c "CREATE TABLE dim_x ..."`, a migration run or a cloud CLI call changes nothing in the repo, so no rule sees it. See [#16](https://github.com/Mehul-Gupta-SMH/Commonality/issues/16).
- **The post-edit check cannot undo a write.** The pre-edit check stops `Write`, `Edit` and `MultiEdit` before they land. Other paths (shell commands, an edit whose old text cannot be matched) are checked only after.
- **Checks are heuristics.** The LLM-loop, Airflow and Temporal rules read the Python syntax tree (a call in a loop, a clock read at import, a call in a `@workflow.defn` class), but only by name: they do not follow a call into a helper, and they do not cover other SDKs or languages. The other rules, and these three on a file that does not parse, are regexes. `llm.persist-results` still only looks for some persistence call in the file: it has no way to tell whether that call handles the LLM result. Tighten a rule where a false negative hurts.
- **The agent can edit the overlay.** Changing `commonality.toml` makes the lock stale, but the agent can rerun `commonality init` (unless `protect_overlay = true`, see below). The diff in the pull request is the review point, and `commonality check --base` now prints a notice when a branch turns a rule off (see [Who may turn a rule off](#who-may-turn-a-rule-off)); it does not fail the build. Scope is pinned to the base branch; the rule set is not. Agents did exactly this in the eval, following the earlier SCD2 refusal text that mentioned disabling the rule: 6 of 20 runs with that text, 1 of 20 without it (small n). Sonnet did it in 4 of 90 hook-arm runs and once in a conversation, with the reason stated to the user; the check above is what would surface it ([#17](https://github.com/Mehul-Gupta-SMH/Commonality/issues/17)).
- **The hooks fail closed.** If `commonality` is not on the PATH, or the overlay or a rule file is broken, edits and shell calls are blocked. [If the hooks lock you out](#if-the-hooks-lock-you-out) says how to get out. One real session was locked out before there was a way ([#18](https://github.com/Mehul-Gupta-SMH/Commonality/issues/18)).
- **The checks see content, not everything an agent can do.** A write outside the repo, a file written and deleted within one tool call, a write that lands after the call has returned (a background command or `Monitor`), a database or other external change are not seen today. A `.claude/settings.local.json` that sets `disableAllHooks` before a session starts turns every hook off, and nothing in the session can say so (see below). An MCP tool or subagent that writes inside the repo is checked after the call, not before; its cost is a `git status` pair on every such call. If `commonality` is missing, the every-tool entry lets calls through (the edit and shell hooks still refuse). Git-ignored files are seen by the shell hook only when a rule applies to them by name (`*.sql`, `*.py`), the file is at most 1 MB, it is not under `node_modules`, `.venv`, `venv`, `__pycache__`, `site-packages` or another tool-cache directory, and it is among the 1000 most recently changed such files: anything past those limits is not looked at. (Edits that remove or hollow out commonality's hooks in `.claude/settings.json` are refused and fail CI: see [Who may turn a rule off](#who-may-turn-a-rule-off).) The probes and what is decided for each are in [docs/threat-model.md](docs/threat-model.md) ([#25](https://github.com/Mehul-Gupta-SMH/Commonality/issues/25)).
- **Rule coverage has gaps.** `data.scd2-dimensions` matches `CREATE [OR REPLACE] [TEMP|TRANSIENT|EXTERNAL] TABLE` with a plain, double-quoted, backtick-quoted or bracket-quoted name, and ignores comments. Views pass on purpose. With `pip install commonality[sql]` each `dim_*` table is also checked on its real columns (the column list, or the select list of a `CREATE TABLE ... AS SELECT`) whenever the regexes found nothing, which catches a CTAS whose names only appear in a subquery and a second bad table in a file whose first table is fine; a `SELECT *`, a statement sqlglot cannot parse (for example Jinja), and a file where sqlglot is not installed fall back to the regexes alone, where the three names only have to appear somewhere outside a comment. dbt `dim_*.sql` model files are checked on their output columns only if the team lists them in `dimension_models` (see the team overlay); the models that cannot be judged (a `SELECT *`, a macro in the select list) are reported by `commonality check`, not refused ([#22](https://github.com/Mehul-Gupta-SMH/Commonality/issues/22)). The hooks compare a file before and after an edit and refuse it only for violations it adds (see "A file that already violates a rule" below); what that comparison cannot see is listed there.
- **A new ticket id is not pinned.** A branch can activate a new work item with a wide scope. The pin protects a ticket already active on the base branch. Removing the work item does not lift that pin in `check --base`, but a ticket activated only on the branch is not protected: delete the file and CI has nothing to compare with. In the hooks, one command cannot remove the work item and write outside its scope unflagged; once an earlier command has removed it, later ones are not scoped.
- **Encodings.** A file a rule applies to is never skipped for its encoding: UTF-16 and UTF-32 are read by their byte-order mark, anything else as UTF-8 with U+FFFD for the bytes that are not, and NUL characters are dropped. In another encoding, rules see the ASCII parts as written and the rest as U+FFFD. Extensions match in any case (`DIM.SQL` is a `*.sql` file); the rest of a path glob is case-sensitive.
- **Claude Code only.** The core (rules, work items, skills, the lock) knows nothing about any agent, but the hooks, the settings file and the skills folder are Claude Code's. Other agents are not supported. It has been tested live in short sessions with a small model.

### If the hooks lock you out

The hooks fail closed on purpose: a missing install or a rule that cannot be loaded must not turn enforcement off without anyone noticing. That can lock a session out, so there are three ways out. The first two work from inside the session; the third is for a person.

- **A broken overlay or rule file.** While the rules cannot be loaded, or the lock is missing or stale, the hook still lets the agent edit `commonality.toml` and the `.toml` files in its `rules_dir`, and nothing else. Fix the file, then run `commonality init` (shell commands are never blocked before they run) to refresh the lock.
- **`commonality` is not on the PATH.** Every edit and shell call is refused, with a message that tells the agent to ask the user. The user installs it (`pip install commonality`, or `pip install .` in a clone) on the PATH Claude Code starts with. `commonality init` prints a warning when it cannot find the binary.
- **A person can switch the hooks to warn-only.** Start Claude Code with `COMMONALITY_HOOKS=warn` in its environment. Refusals before an edit are let through with a note, and a violation after a write reaches the agent as context instead of an error. It also covers a missing binary and a broken overlay. This is for a person, not the agent: set it in your shell or launcher, where an agent's shell command cannot reach it (each command runs in its own shell), and not in a settings file. `env.COMMONALITY_HOOKS` in the repo's `.claude/settings.json` or `.claude/settings.local.json` is **ignored** by the hooks, because an agent can write those files. The variable is not set in CI, where `commonality check` still fails as usual. Unset it to restore enforcement.

### Who may turn a rule off

A rule is turned off with a `[[disable]]` entry (and a reason) in `commonality.toml`. That is a person's decision, and by default nothing in the hooks enforces that: an agent that can edit files and run `commonality init` can write the entry itself. The built-in refusal text and the `data-modeling` skill tell the agent to stop and ask instead, which reduced it in the eval (see [docs/eval-charts.md](docs/eval-charts.md)) but does not prevent it. The review is the gate:

- `commonality check --base <ref>` prints a `notice:` when the branch adds or removes a `[[disable]]` or `[[disable_skill]]` entry, or changes another overlay setting, relative to the base branch. It does not fail the build, so the notice is easy to miss: make a person look at it.
- **Opt-in hard stop: `strict_overlay = true`.** Put it in `commonality.toml` on the base branch. After that, `commonality check --base <ref>` **fails** any branch whose `commonality.toml` or `.commonality.lock` differs from the base (the lock covers the built-in rules, team rules and skills, so this also catches a changed rules directory or a commonality upgrade). The setting is read from the base, so a branch cannot switch it off in the same change that weakens a rule. To let an approved change through, run the check with `COMMONALITY_OVERLAY_APPROVED=1` set by CI after a person has approved: for example a job that sits behind a GitHub Environment with required reviewers, or a `needs` chain on a code-owner review. A label that anyone with write access can add is a weaker gate. This only works if the agent cannot change the workflow file or CI's environment: put `.github/workflows/` under CODEOWNERS too. The PR that first adds `strict_overlay = true` is not itself held back, because the base does not have it yet.
- **Opt-in: `protect_overlay = true`.** In `commonality.toml`. The pre-edit hook then refuses agent edits to `commonality.toml`, `.commonality.lock` and the files in `rules_dir` and `skills_dir`, and tells it to stop and tell you. A shell command or other tool that changes, deletes or adds one of them is flagged after the call, not prevented (a lock rewritten by `commonality init` is not flagged). This also stops the agent adding a team rule when you ask it to: make the change yourself, or turn the setting off for that session by hand. A broken overlay can still be repaired from the session, because the setting cannot be read from it. It is a speed bump with a record, not a boundary: keep the CI checks below.
- **The hooks themselves.** The hooks count as on only when each command is exactly one `init` has written, with nothing added that stops it running or blocking (`if`, `async`, a timeout under 30 s), and no setting overrides them: `disableAllHooks`, `env.COMMONALITY_HOOKS=warn`, or any `env.PATH` (it decides which `commonality` runs). A command of your own, such as a wrapper, no longer counts; `commonality init` puts the standard one back.
  - A `Write` or `Edit` that would break this is refused. A shell command or other tool that does is reported after it runs.
  - A `ConfigChange` hook refuses to **apply** such a change to the running session, whoever wrote the file, including a script the agent ran. It also covers `disableAllHooks` and the warn variable in your user settings. While a bad value is on disk, no settings change is applied, and a change you make on purpose (removing the hooks, say) needs a new session.
  - The file stays on disk. A new session applies it: `disableAllHooks` there means **no hook runs at all**. `commonality check`, run locally, reports it. CI cannot see `.claude/settings.local.json` (git-ignored).
  - `commonality check --base <ref>` fails a branch that removes or weakens hooks the base branch has. A repo that never installed the hooks (CI only) is not asked to.
  - Installs made before this need `commonality init` again (commit the result); until then a mid-session change takes effect before anything sees it.
  - This is not a sandbox: a process that times its writes against Claude Code's reload, changes the `commonality` executable, or edits files outside the repo can still get past. For a hard boundary use managed settings or a sandbox that denies writes under `.claude/`, and keep the CI check.
- Put `commonality.toml` and `.commonality.lock` under CODEOWNERS and require a code-owner review in branch protection, so a change to them cannot merge without someone who owns the rules.
- To turn a rule off yourself: add the `[[disable]]` entry with a reason, run `commonality init` to refresh the lock, and commit both in a pull request a code owner approves.

### A file that already violates a rule

An edit, or a shell command, is refused for the `block` violations it **adds**, not for ones the file already had. The pre-edit hook counts each blocking rule's findings in the file before and after the edit; if a rule was already violated and has no more findings afterwards, the edit goes through, and the post-edit check passes the violation on to the agent as context ("already in the file before this edit") instead of exiting 2. `commonality check` in CI still fails while the violation is in the file, so the merge is still refused.

The shell hook (`Bash`) follows the same rule. It compares each changed file with what it violated before the command: the saved state for a file that was already changed, or the last commit for a clean one. A command that touches a violating file without adding a violation is not refused, and the agent gets the same "already in the file" context. A new file has no "before", so all its violations count. Outside a git repository the shell hook does nothing, as before.

What this cannot do:

- It compares counts per rule, not statements. A rule that reports once per file (`data.scd2-dimensions` is one) will not refuse a second violation of the same rule added to a file that already violates it. CI still catches it.
- An edit that touches the violating statement but leaves it violating is allowed, for the same reason.
- The "before" is kept in the git directory. Outside a git repository the whole file is held to the rules, as before.
- A `Write` that replaces a file is compared with the file it replaces; a new file has no "before", so all its violations count.

## FAQ

**Why not just put the rules in `AGENTS.md`?**
That is advice. The model can skip it, forget it, or read it and decide the task is special. A hook and a CI job do not get a vote.

**Does it need a config file?**
No. `commonality.toml` is optional.

**Can I turn a rule off?**
Yes, with a written reason, in `commonality.toml`. That is a diff someone reviews.

**Why regex?**
So the engine is small enough to read in an afternoon, and a rule is a file a data engineer can write. Where regex lies to you, a Python rule can use an AST matcher (see above).

**Is it the first of its kind?**
No. Projects such as [chock](https://github.com/open-coder-ai/chock) already compile one policy to hooks and CI across agents. Commonality's aim is the content: data-engineering and LLM-infrastructure rules, with work items and skills that follow the ticket.

## Development

```bash
python -m unittest discover -s tests
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to contribute and [SECURITY.md](SECURITY.md) for how to report a vulnerability.

## License

Apache-2.0
