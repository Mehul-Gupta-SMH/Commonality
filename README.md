# commonality

Engineering discipline for AI coding agents, as declarative rules that are **enforced**, not just suggested.

`AGENTS.md` is advice the model can skip. commonality puts the rules where it can't: a hook that blocks edits until the rules are installed, a check that runs after every edit, and a CI command as the backstop.

- **Declarative first.** A rule is a small TOML file. Adding, changing or removing one is a pull request.
- **Opinionated defaults, team overlay.** Built-in rules are a baseline. A team's `commonality.toml` disables, adds or replaces rules on top, so there is no need to fork, and upgrades stay painless.
- **Every exception is auditable.** Disabling a rule requires a written reason.
- **Harness-neutral core.** Rules know nothing about any agent. Thin adapters (Claude Code today, Codex by config) call the same checker.

## Quickstart

```bash
pip install commonality        # or: pip install -e . from a clone (Python 3.11+)
commonality init               # writes .commonality.lock and the Claude Code hooks
git add .commonality.lock .claude/settings.json
```

After `init`:

1. **Gate.** A `PreToolUse` hook blocks every edit/write tool call while `.commonality.lock` is missing or doesn't match the installed rules, and tells the agent to run `commonality init`. For `Write`, `Edit` and `MultiEdit` it also works out the file as it would be after the edit and refuses the edit before it lands if that breaks a `block` rule. The hook command fails closed: if `commonality` is not installed where the agent runs, edits are blocked with a message instead of the hook silently doing nothing.
2. **Check.** A `PostToolUse` hook runs the rules on each edited file. `block` rules stop the agent and show the reason; `warn` rules are passed to it as context.
3. **Backstop.** CI runs `commonality check` over all tracked files and fails on `block` violations or a stale lock:

```yaml
# .github/workflows/commonality.yml (steps)
- run: pip install commonality
- run: commonality check --base origin/${{ github.base_ref }}   # on pull_request; checkout needs fetch-depth: 0
```

## Default rules

| id | severity | what it enforces |
|---|---|---|
| `data.scd2-dimensions` | block | A `dim_*` table must have `effective_from`, `effective_to` and `is_current` (SCD Type 2) |
| `llm.batch-not-loop` | warn | No single-request LLM call inside a `for`/`while` body; use a batch API or bounded concurrency |
| `data.backfill-idempotent` | warn | Only for `kind = "backfill"` work items: SQL must be re-runnable (MERGE, ON CONFLICT, INSERT OVERWRITE or DELETE first) |
| `llm.persist-results` | warn | Files that call an LLM must persist results somewhere, so a crash doesn't lose paid work |

## Writing a rule

```toml
id = "data.scd2-dimensions"
severity = "block"                 # "block" (default) or "warn"
applies_to = ["*.sql"]             # path globs, matched from the right
message = "Dimension tables default to SCD Type 2 ..."   # what the agent reads, make it actionable
when = '(?is)create\s+table\s+[\w."]*dim_'               # optional: only check files matching this
require = ['(?i)\beffective_from\b', '(?i)\bis_current\b']   # all must match
forbid = []                                                  # none may match
```

A rule needs `id`, `message`, `applies_to`, and at least one of `require`/`forbid`.

## Work items

A data-engineering ticket becomes a small TOML file; the active one decides which rules apply and what the agent may touch.

```toml
# DE-142.toml
id = "DE-142"
kind = "backfill"                  # selects rules that list this kind
scope = ["warehouse/*"]            # optional: edits outside these globs are blocked
notes = "Re-load fact_sales for 2026-01; must be re-runnable"
```

```bash
commonality work DE-142.toml       # activate: copies it to .commonality/work-item.toml
commonality work                   # show the active item
commonality work --clear
```

- A rule with `kinds = ["backfill"]` applies only while the active item has that kind. Rules without `kinds` always apply (the baseline).
- With `scope` set, the PreToolUse hook blocks edits to files outside it. Globs use `fnmatch`, so `*` also crosses `/`.
- Commit `.commonality/work-item.toml` with the change so CI applies the same kind.
- CI enforces scope too: `commonality check --base origin/main` fails if any file changed since the merge base is outside `scope`. The lock, `.commonality/` and `.claude/skills/` files are exempt (skills are byte-checked by the lock); `.claude/settings.json` is not, so install commonality on the base branch first. Without `--base`, scope is not checked. In GitHub Actions use `actions/checkout` with `fetch-depth: 0`.
- Scope is pinned to the base branch. If `.commonality/work-item.toml` on `--base` has the same `id`, CI uses that copy: changing its `kind` or `scope` on the branch fails the check, and the diff is judged against the base's scope. To change a scope, merge the change to the base branch first. A different `id` counts as activating a new ticket and is not pinned, so the pin protects only a ticket that was activated on the base branch in an earlier, reviewed change.

## Skills

Rules enforce; skills guide. Commonality ships a few skills and installs them into `.claude/skills/`, chosen by the active work item's `kind` the same way kind-gated rules are. When a skill and a rule disagree, the rule wins.

| Skill | Installed for | What it covers |
|---|---|---|
| `ponytail` | always | Smallest complete change (adapted from [ponytail](https://github.com/dietrichgebert/ponytail), MIT; notice in its folder) |
| `ticket-to-work-item` | always | Turn a ticket (Azure DevOps, Jira) into a work-item file with kind, scope and notes |
| `handoff-note` | always | What changed, what was verified, what was skipped, risks, next step |
| `backfill-runbook` | `backfill` | Window, re-runnable write, dry run, undo, reconciliation |
| `data-modeling` | `model`, `dimension`, `schema-change` | Grain, fact vs dimension, SCD history, landing/staging/prod and bronze/silver/gold layers |
| `schema-change` | `schema-change` | Find readers, expand-migrate-contract, deprecate instead of break |
| `sql-review` | `model`, `dimension`, `schema-change`, `backfill`, `pipeline` | Join fan-out, NULLs, time handling, partition pruning |
| `data-quality-tests` | `model`, `dimension`, `schema-change`, `pipeline` | Grain, keys, integrity, freshness; what blocks vs alerts |
| `llm-batch-pipeline` | `llm-pipeline` | Batching, idempotent keys, persistence, spend cap, validation |

- `commonality init` installs the always-on skills; `commonality work FILE` swaps in the kind's skills and removes the previous kind's. Skills you wrote yourself are never touched.
- The lock covers the skill files, and the gate and `commonality check` fail if an installed skill is missing or edited, so the agent cannot quietly rewrite its own instructions.
- Which skill goes with which kind is `commonality/skills/skills.toml`. Commit `.claude/skills/` with the work item.
- Codex has no skills folder; its equivalent (a generated block in `AGENTS.md`) is not built yet.

## Team overlay

`commonality.toml` at the repo root:

```toml
rules_dir = "team-rules"           # extra *.toml rules; same id as a built-in replaces it

[[disable]]
id = "data.scd2-dimensions"
reason = "Type 1 by design: this warehouse keeps no history"   # required
```

Run `commonality init` after changing rules or the overlay to refresh the lock. Who may change rules, and how forks sync with upstream, is your organisation's call; commonality only records which rule set is in force.

## Codex

Codex hooks use the same exit-2-to-block contract. Add to your Codex config (project `.codex/` layer must be trusted, and the hook reviewed in `/hooks`):

```toml
[[hooks.PreToolUse]]
matcher = "apply_patch|Edit|Write"
[[hooks.PreToolUse.hooks]]
type = "command"
command = "commonality hook"

[[hooks.PostToolUse]]
matcher = "apply_patch|Edit|Write"
[[hooks.PostToolUse.hooks]]
type = "command"
command = "commonality hook"
```

Not yet tested against a live Codex session. The `apply_patch` path extraction is written from the documented patch format.

## Limits, stated plainly

- **Hooks are a guardrail, not a wall.** An agent can often make an equivalent change through another tool path (for example a shell command), which edit hooks don't see. CI is the real boundary; keep it on.
- **The gate checks the lock, not intent.** An agent can run `commonality init` itself. That is intended: the gate makes sure the rules are installed and current, and CI verifies the committed lock.
- **Checks are regex heuristics.** `llm.persist-results` only looks for some persistence call in the file. Tighten rules, or add AST-based checks later, where false negatives hurt.
- **Not the first of its kind.** Projects such as [chock](https://github.com/open-coder-ai/chock) already compile one policy to hooks and CI across agents. commonality's aim is the content: data-engineering and LLM-infrastructure rules, with a small engine anyone can read in an afternoon.

## Development

```bash
python -m unittest discover -s tests
```

## License

Apache-2.0
