"""commonality init | check [paths] | work [FILE|--clear] | hook (called by the agent harness). Add --debug for tracebacks."""
import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path, PurePath

from . import core, sql_checks

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
MATCHER = "Edit|Write|MultiEdit|NotebookEdit|Bash"
HOOK = "commonality hook"
# Fails closed: a missing install would otherwise make the hook a silent no-op (exit 127 does not block).
# COMMONALITY_HOOKS=warn is the way out for a person: set in the environment Claude Code starts in (a shell command
# runs in its own shell, so an agent cannot set it for the hooks that way).
HOOK_CMD = ('command -v commonality >/dev/null 2>&1 || { '
            '[ "$COMMONALITY_HOOKS" = warn ] && { echo "commonality is not installed here: its rules are NOT enforced '
            '(COMMONALITY_HOOKS=warn)" >&2; exit 0; }; '
            'echo "commonality is not installed here, so edits and shell calls are blocked. Tell the user. They can '
            'install it (pip install commonality, or pip install . in a clone), start Claude Code with '
            'COMMONALITY_HOOKS=warn to run without enforcement, or remove the hooks from .claude/settings.json by hand." '
            '>&2; exit 2; }; ' + HOOK)

# A second hook entry, on every other tool, runs the shell hook's before/after comparison around anything else that may
# write files (MCP tools, subagents). It leaves out the edit tools and Bash (the first entry covers them) and tools that
# only read, so no process is started for them. It fails open when commonality is missing: the first entry still refuses
# edits and shell calls, and refusing every tool would leave a locked-out session unable to even read.
OTHER_HOOK = "commonality hook other"
OTHER_CMD = "command -v commonality >/dev/null 2>&1 || exit 0; " + OTHER_HOOK
READ_ONLY_TOOLS = {"Read", "Glob", "Grep", "LS", "NotebookRead", "WebFetch", "WebSearch", "TodoWrite"}
# Claude Code reads a matcher with these characters as a JavaScript regex, so this means "any tool not listed".
OTHER_MATCHER = "^(?!(" + "|".join(sorted(EDIT_TOOLS | READ_ONLY_TOOLS | {"Bash"})) + ")$)"


# Every command `init` has ever written. A hook command that names commonality and is not one of these was rewritten:
# `true # commonality hook` contains the name and runs nothing.
KNOWN_CMDS = {HOOK_CMD, OTHER_CMD, HOOK,
              ('command -v commonality >/dev/null 2>&1 || { echo "commonality is not installed here, so its rules are '
               'not enforced: install it, or remove its hooks from .claude/settings.json" >&2; exit 2; }; ' + HOOK)}

SETTINGS = ".claude/settings.json"
LOCAL_SETTINGS = ".claude/settings.local.json"  # git-ignored, so CI never sees it
REQUIRED_TOOLS = {"Edit", "Write", "MultiEdit", "Bash"}


def _off_switch(text):
    """Why a settings file, project or local, turns enforcement off, or None."""
    try:
        settings = json.loads(text)
        if settings.get("disableAllHooks"):
            return "disableAllHooks is set"
        if (settings.get("env") or {}).get("COMMONALITY_HOOKS") == "warn":
            return "env sets COMMONALITY_HOOKS=warn"
    except (ValueError, AttributeError, TypeError):
        pass
    return None


def _stops_working(hook):
    """True if a hook's other keys keep its command from blocking: not a command hook, async, conditional, or timed out."""
    timeout = hook.get("timeout", 600)
    return (hook.get("type") != "command" or bool(set(hook) - {"type", "command", "timeout", "statusMessage"})
            or not isinstance(timeout, (int, float)) or timeout < 60)


def _path_moved(was, now):
    """True if `now` sets env.PATH to something `was` did not: the hooks would look for `commonality` somewhere else."""
    def path(text):
        try:
            return (json.loads(text).get("env") or {}).get("PATH")
        except (ValueError, AttributeError, TypeError):
            return None
    return path(now) is not None and path(now) != path(was)


def _checks_failed_commands(text):
    try:
        return any(h.get("command") in KNOWN_CMDS - {OTHER_CMD} and "Bash" in e.get("matcher", "").split("|")
                   for e in json.loads(text)["hooks"]["PostToolUseFailure"] for h in e["hooks"])
    except (ValueError, KeyError, AttributeError, TypeError):
        return False


def _commands_problem(text):
    """None if a settings.json runs commonality's own commands before and after Edit, Write, MultiEdit and Bash, else why not."""
    try:
        hooks = json.loads(text).get("hooks", {})
        if any(HOOK in h.get("command", "") and h["command"] not in KNOWN_CMDS
               for entries in hooks.values() for e in entries for h in e.get("hooks", [])):
            return "a commonality hook command was rewritten"
        if any(HOOK in h.get("command", "") and _stops_working(h)
               for entries in hooks.values() for e in entries for h in e.get("hooks", [])):
            return "a commonality hook was made async, conditional, too short-lived or not a command"
        for event in ("PreToolUse", "PostToolUse"):
            if not any(HOOK in h.get("command", "") and OTHER_HOOK not in h.get("command", "")
                       and REQUIRED_TOOLS <= set(e.get("matcher", "").split("|"))
                       for e in hooks.get(event, []) for h in e.get("hooks", [])):
                return f"no {event} hook runs `commonality hook` on Edit, Write, MultiEdit and Bash"
    except (ValueError, AttributeError, TypeError):
        return "it is not a JSON settings file"
    return None


def _settings_problem(text):
    return _off_switch(text) or _commands_problem(text)


def _runs_on_every_tool(text):
    """True if a settings.json runs the check around every tool, also a failed one."""
    try:
        hooks = json.loads(text)["hooks"]
        return all(any(e.get("matcher") in ("*", OTHER_MATCHER) and h.get("command") == OTHER_CMD for e in hooks[event] for h in e["hooks"])
                   for event in ("PreToolUse", "PostToolUse", "PostToolUseFailure"))
    except (ValueError, KeyError, AttributeError, TypeError):
        return False


def _hooks_lost(was, now):
    """Why the settings.json text `now` stops running hooks that `was` runs, or None."""
    if _commands_problem(was) is None:
        if why := _commands_problem(now):
            return why
        if (why := _off_switch(now)) and not _off_switch(was):
            return why
        if _path_moved(was, now):
            return "env changes PATH"
        if _checks_failed_commands(was) and not _checks_failed_commands(now):
            return "the check after a failed command was removed"
    if _runs_on_every_tool(was) and not _runs_on_every_tool(now):
        return "the check after every tool call was removed or weakened"
    return None


def _read_or_empty(path):
    try:
        return Path(path).read_text()
    except (OSError, UnicodeDecodeError):
        return ""


def _settings_lost(path, was, now):
    """Why changing the settings file `path` from `was` to `now` would turn enforcement off, or None."""
    if path == SETTINGS:
        return _hooks_lost(was, now)
    why = _off_switch(now)  # a local file cannot remove the project's hooks, only switch them off
    if why and not _off_switch(was):
        return why
    return "env changes PATH" if _path_moved(was, now) else None


def _read_if_there(path):
    return _read_or_empty(path) if Path(path).exists() else None


def _restore_settings(root, gitdir, before):
    """Write back a settings file that a call changed so as to turn the hooks off, so enforcement is on again for the next
    call. `before` is {path: text, or None for no file}. The replaced text is kept under the git directory. Returns a line
    for each file."""
    lines = []
    for p, was in before.items():
        f = Path(root) / p
        now = _read_or_empty(f)
        if not (why := _settings_lost(p, was or "", now)):
            continue
        line = f"{p}: the command stopped it from running commonality's hooks ({why})"
        try:
            kept = gitdir / "commonality-replaced-settings" / f"{time.time_ns()}-{f.name}"
            kept.parent.mkdir(exist_ok=True)
            kept.write_text(now)
            f.unlink(missing_ok=True)  # never write through a symlink the command may have put here
            if was is not None:
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(was)
            line += (f"; commonality put back what it held before the command (the replaced text is in {kept}). "
                     "Do not redo the change; ask the user")
        except OSError as e:
            line += f"; it could not be restored ({e}). Restore it and tell the user"
        lines.append(line)
    return lines


def _protected_prefixes(root):
    """With `protect_overlay = true` in commonality.toml, the paths only a person changes: the overlay, the lock and the
    team's rule and skill directories. None when the setting is off or the overlay cannot be read (so a broken overlay
    can still be repaired, see _config_edit)."""
    try:
        overlay = tomllib.loads((Path(root) / core.OVERLAY).read_text())
    except (OSError, ValueError):
        return None
    if overlay.get("protect_overlay") is not True:
        return None
    dirs = [os.path.normpath(d).replace(os.sep, "/") for k in ("rules_dir", "skills_dir") if isinstance(d := overlay.get(k), str)]
    return [core.OVERLAY, core.LOCK, *dirs]


def _under(rel, prefixes):
    return any(rel == p or rel.startswith(p + "/") for p in prefixes)


def _protected_files(root, prefixes):
    """{path: hash} of the protected files, except the lock: `commonality init` rewrites that whenever rules are upgraded."""
    files = {}
    for p in prefixes:
        top = Path(root) / p
        for f in ([top] if top.is_file() else top.rglob("*") if top.is_dir() else []):
            if f.is_file() and p != core.LOCK:
                files[f.relative_to(root).as_posix()] = hashlib.sha256(f.read_bytes()).hexdigest()
    return files


def _violations(root, rules, paths, kind=None):
    for p in paths:
        try:
            text = core.read_source(Path(root) / p)
        except (FileNotFoundError, IsADirectoryError):
            continue
        for rule, detail in core.check_text(rules, p, text, kind):
            yield p, rule, detail


def _fmt(p, r, detail):
    return f"{p}: [{r.severity}] {r.id}: {r.message} ({detail})"


def _preexisting(before, after):
    """Rule ids whose findings an edit did not add: the rule was already violated and has no more findings now."""
    return {rid for rid, n in after.items() if n <= before.get(rid, 0)}


def _counts(found):
    """{rule id: number of block-severity findings} from (rule, detail) pairs."""
    counts = {}
    for r, _ in found:
        if r.severity == "block":
            counts[r.id] = counts.get(r.id, 0) + 1
    return counts


def _edit_snapshot(root, path):
    """Where the pre-edit hook leaves what `path` violated before the edit, for the post-edit hook: one file per
    edited path in the git directory, so parallel edits of different files do not overwrite each other. None outside git."""
    top = _git(root, "rev-parse", "--git-dir")
    if top.returncode:
        return None
    return Path(root, top.stdout.strip()) / "commonality-edit-snapshots" / (hashlib.sha256(path.encode(errors="surrogateescape")).hexdigest()[:24] + ".json")


def _scoped(p):
    """False for files commonality itself writes: the lock, the work item, installed skills (byte-checked by the lock)."""
    return p != core.LOCK and not p.startswith((".commonality/", core.SKILLS_DIR + "/"))


def _names(root, *args):
    """File names from a git command run with -z: exactly as they are on disk, never quoted or split at a space."""
    r = _git(root, *args)
    r.check_returncode()
    return [p for p in r.stdout.split("\0") if p]


def _changed_files(root, base):
    return [p for p in _names(root, "diff", "--name-only", "-z", f"{base}...HEAD") if _scoped(p)]


def _base_work_item(root, base):
    """The work item committed on `base`, or None if there is none (or it is unreadable)."""
    r = subprocess.run(["git", "show", f"{base}:{core.WORK_ITEM}"], cwd=root, capture_output=True, text=True)
    try:
        return core.parse_work_item(r.stdout) if r.returncode == 0 else None
    except ValueError:
        return None


def _overlay_changes(root, base):
    """What this branch changed in commonality.toml relative to `base`: a rule or skill turned off, or another setting."""
    now = tomllib.loads((Path(root) / core.OVERLAY).read_text()) if (Path(root) / core.OVERLAY).exists() else {}
    shown = _git(root, "show", f"{base}:{core.OVERLAY}")
    old = tomllib.loads(shown.stdout) if shown.returncode == 0 else {}
    notes = []
    for key, what in (("disable", "rule"), ("disable_skill", "skill")):
        was = {d["id"] for d in old.get(key, [])}
        for d in now.get(key, []):
            if d["id"] not in was:
                notes.append(f"{what} turned off: {d['id']} (reason: {d.get('reason') or 'none given'})")
        notes += [f"{what} turned back on: {i}" for i in sorted(was - {d["id"] for d in now.get(key, [])})]
    notes += [f"setting changed: {k}" for k in sorted(set(old) | set(now)) if k not in ("disable", "disable_skill") and old.get(k) != now.get(k)]
    return notes


def _strict_overlay_problem(root, base):
    """With `strict_overlay = true` in commonality.toml *on the base branch*, a branch may not change commonality.toml
    or the lock (which covers the rules, team rules and skills) without approval. The setting is read from the base so
    a branch cannot switch it off in the same change. CI grants approval for a run by setting COMMONALITY_OVERLAY_APPROVED=1
    (for example after a code-owner review); the agent does not control CI's environment."""
    shown = _git(root, "show", f"{base}:{core.OVERLAY}")
    if shown.returncode or tomllib.loads(shown.stdout).get("strict_overlay") is not True:
        return None
    changed = []
    for name in (core.OVERLAY, core.LOCK):
        was = _git(root, "show", f"{base}:{name}")
        here = Path(root) / name
        if (was.stdout if was.returncode == 0 else None) != (here.read_text() if here.exists() else None):
            changed.append(name)
    if not changed:
        return None
    if os.environ.get("COMMONALITY_OVERLAY_APPROVED") == "1":
        print(f"notice: {' and '.join(changed)} changed; accepted because COMMONALITY_OVERLAY_APPROVED=1 is set for this run")
        return None
    return (f"{' and '.join(changed)} changed on this branch, and {core.OVERLAY} on {base} sets strict_overlay = true. "
            "A person must approve a change to the rules: have a code owner review it, then run this check with "
            "COMMONALITY_OVERLAY_APPROVED=1 (or merge it with the repository's bypass). The agent should stop and ask the user.")


def cmd_check(args):
    root = Path.cwd()
    base = None
    if args[:1] == ["--base"]:
        if len(args) < 2:
            print("--base needs a git ref")
            return 1
        base, args = args[1], args[2:]
    paths = args or _names(root, "ls-files", "-z")
    failed = False
    if problem := core.lock_problem(root):
        print(problem)
        failed = True
    item = core.load_work_item(root)
    settings, reported = Path(root) / SETTINGS, False
    if settings.exists() and HOOK in settings.read_text() and (why := _settings_problem(settings.read_text())):
        print(f"{SETTINGS} runs commonality's hooks only in part: {why}. Run `commonality init`, or remove that setting.")
        failed = reported = True
    if why := _off_switch(_read_or_empty(Path(root) / LOCAL_SETTINGS)):  # a person's own choice, so a notice
        print(f"notice: {LOCAL_SETTINGS} turns commonality's hooks off here ({why}). If you did not set this, remove it.")
    if base and (was := _git(root, "show", f"{base}:{SETTINGS}")).returncode == 0:
        # the base runs commonality's hooks, so the branch may not stop them (a repo that never installed them is not asked to)
        why = _hooks_lost(was.stdout, settings.read_text() if settings.exists() else "")
        if why and not settings.exists():
            why = "the file was removed"
        if why and not reported:
            print(f"{SETTINGS}: commonality's hooks were removed or weakened on this branch ({why}); {base} has them. "
                  "Ask the user: only a person should do that.")
            failed = True
    if base and (notes := _overlay_changes(root, base)):  # a notice, not a failure: a person reviews this in the PR
        print(f"notice: {core.OVERLAY} changed on this branch relative to {base}; a person should review it (an agent should not make these changes on its own):")
        print("\n".join("  - " + n for n in notes))
    if base and (problem := _strict_overlay_problem(root, base)):
        print(problem)
        failed = True
    if base:
        pinned = _base_work_item(root, base)
        if pinned and not item:  # removing the file does not lift the pin: this branch is still the base's ticket
            print(f"notice: work item {pinned['id']} is removed on this branch; {base} still has it, so its kind and scope "
                  "apply to this branch's changes. Removing it alone is fine.")
            item = pinned
        elif pinned and pinned["id"] == item["id"]:  # same ticket already active on base: base wins
            if any(pinned.get(k) != item.get(k) for k in ("kind", "scope")):
                print(f"work item {item['id']}: kind or scope changed on this branch; "
                      f"it is pinned to {base} (kind={pinned['kind']}, scope={pinned.get('scope', 'any')})")
                failed = True
            item = pinned
        if item and item.get("scope"):
            try:
                changed = _changed_files(root, base)
            except subprocess.CalledProcessError as e:
                print(f"cannot diff against {base}: {e.stderr.strip() or e}")
                return 1
            for p in changed:
                if problem := core.scope_problem(item, p):
                    print(problem)
                    failed = True
    if item and (problem := core.kind_problem(root, item["kind"])):
        print(("error: " if core.strict_kinds(root) else "warning: ") + problem)
        failed |= core.strict_kinds(root)
    rules = core.load_rules(root)
    if not sql_checks.available() and (needs := [r.id for r in rules if r.sql]):
        print(f"notice: sqlglot is not installed, so the SQL parser checks of {', '.join(needs)} are off and only their regexes "
              "run (a CREATE TABLE ... AS SELECT is not checked on its real columns). pip install commonality[sql] turns them on.")
    for p in paths:
        if any(r.sql and core.is_model(r, p) for r in rules):
            try:
                text = core.read_source(Path(root) / p)
            except (FileNotFoundError, IsADirectoryError):
                continue
            for r, reason in core.unjudged_models(rules, p, text):
                print(f"notice: {p} is a dbt model for {r.id} but is not checked: {reason}.")
    for p, r, detail in _violations(root, rules, paths, item and item["kind"]):
        print(_fmt(p, r, detail))
        failed |= r.severity == "block"
    return 1 if failed else 0


def cmd_init():
    root = Path.cwd()
    core.load_rules(root)  # fail early on a broken rule or overlay
    (root / core.LOCK).write_text(core.lock_hash(root) + "\n")
    item = core.load_work_item(root)
    core.install_skills(root, item and item["kind"])
    f = root / ".claude" / "settings.json"
    f.parent.mkdir(exist_ok=True)
    settings = json.loads(f.read_text()) if f.exists() else {}
    wanted = (("PreToolUse", MATCHER), ("PostToolUse", MATCHER), ("PostToolUseFailure", "Bash"))  # a failed command wrote too
    for event, matcher in wanted:
        entries = settings.setdefault("hooks", {}).setdefault(event, [])
        for command, on, other in ((HOOK_CMD, matcher, False), (OTHER_CMD, OTHER_MATCHER, True)):
            ours = [(e, h) for e in entries for h in e["hooks"] if HOOK in h["command"] and (OTHER_HOOK in h["command"]) == other]
            for e, h in ours:  # upgrade older installs in place
                h["command"], e["matcher"] = command, on
            if not ours:
                entries.append({"matcher": on, "hooks": [{"type": "command", "command": command}]})
    f.write_text(json.dumps(settings, indent=2) + "\n")
    print(f"wrote {core.LOCK}, skills in {core.SKILLS_DIR}/ and Claude Code hooks in {f}")
    if not shutil.which("commonality"):
        print("warning: `commonality` is not on the PATH here. The hooks call it, and while it is missing every edit "
              "and shell call in Claude Code is blocked. Put it on the PATH that Claude Code starts with "
              "(pip install commonality, or pip install . in a clone), or start Claude Code with "
              "COMMONALITY_HOOKS=warn to run without enforcement.", file=sys.stderr)
    return 0


def cmd_work(args):
    root = Path.cwd()
    f = root / core.WORK_ITEM
    if args == ["--clear"]:
        f.unlink(missing_ok=True)
        core.install_skills(root, None)
        print("no active work item")
    elif args:
        item = core.read_work_item(args[0])  # validate before activating
        if problem := core.kind_problem(root, item["kind"]):
            print(("error: " if core.strict_kinds(root) else "warning: ") + problem, file=sys.stderr)
            if core.strict_kinds(root):
                return 1
        f.parent.mkdir(exist_ok=True)
        shutil.copyfile(args[0], f)
        core.install_skills(root, core.read_work_item(f)["kind"])
        print(f"active work item: {core.read_work_item(f)['id']} (commit {core.WORK_ITEM} so CI applies it)")
    elif item := core.load_work_item(root):
        print(f"{item['id']} kind={item['kind']} scope={item.get('scope', 'any')}")
    else:
        print("no active work item")
    return 0


def _find_root(cwd):
    """The repo root for a hook running in `cwd`, which may be a subdirectory (the agent can `cd`).
    The nearest ancestor holding the lock; failing that the nearest with commonality.toml, then the nearest
    with a .git entry. With no marker anywhere, `cwd` itself: the caller then reports the missing lock
    instead of guessing a parent."""
    start = Path(cwd).resolve()
    for marker in (core.LOCK, core.OVERLAY, ".git"):
        for d in (start, *start.parents):
            if (d / marker).exists():
                return d
    return start


def _rel(root, p, cwd=None):
    """`p` relative to the repo root. A relative `p` is relative to `cwd` (the directory the agent is in),
    not to the root; a path outside the root is returned as it is."""
    q = Path(p)
    if not q.is_absolute():
        q = Path(cwd or root) / q
    try:
        return Path(os.path.normpath(q)).relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        try:
            return Path(os.path.normpath(q.resolve())).relative_to(Path(root).resolve()).as_posix()
        except ValueError:
            return Path(os.path.normpath(q)).as_posix()


def _proposed(root, tool, ti, cwd=None):
    """Yield (path relative to root, text) for the file as it would be after this Write/Edit/MultiEdit, if we can tell."""
    p = ti.get("file_path")
    if not p:
        return
    rel = _rel(root, p, cwd)
    if tool == "Write":
        yield rel, ti.get("content", "")
    elif tool in ("Edit", "MultiEdit"):
        try:
            text = core.read_source(Path(root) / rel)
        except (FileNotFoundError, IsADirectoryError):
            return
        for e in ti.get("edits", []) if tool == "MultiEdit" else [ti]:
            old, new = e.get("old_string"), e.get("new_string")
            if not old or new is None or old not in text:
                return  # cannot tell what this would produce; the post-edit check still runs
            text = text.replace(old, new) if e.get("replace_all") else text.replace(old, new, 1)
        yield rel, text


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, encoding="utf-8", errors="surrogateescape")


# Git does not list ignored files, so a command that writes to `scratch/` or a generator that writes to dbt's `target/` would
# leave no trace in `git status`. The shell hook also looks at ignored files a rule applies to, within these limits.
HEAVY_DIRS = {"node_modules", ".venv", "venv", "__pycache__", ".git", "site-packages", ".tox", ".nox", ".mypy_cache",
              ".pytest_cache", ".ruff_cache", ".eggs"}
MAX_IGNORED_FILES = 1000
MAX_IGNORED_BYTES = 1_000_000


def _ignored_files(top, globs):
    """{path relative to `top`: hash} for git-ignored files whose name matches one of `globs` (the rules' `applies_to`).
    Directories in HEAVY_DIRS are not entered, a file over MAX_IGNORED_BYTES is skipped, and only the MAX_IGNORED_FILES
    most recently changed are read (so a file a command just wrote is among them), so the hook stays fast in a repo with a
    big ignored tree. Anything beyond those limits is not seen."""
    found = []  # (ctime, path)
    if not globs:
        return {}

    def take(rel):
        f = Path(top, rel)
        if core.matches(rel, globs):
            try:
                if f.is_file() and (st := f.stat()).st_size <= MAX_IGNORED_BYTES:
                    found.append((st.st_ctime, rel))
            except OSError:
                pass

    # --directory lists an ignored directory as one entry instead of walking all of it, so node_modules stays cheap
    for e in _git(top, "ls-files", "--others", "--ignored", "--exclude-standard", "--directory", "-z").stdout.split("\0"):
        if not e:
            continue
        if e.endswith("/"):
            if Path(e).name in HEAVY_DIRS:
                continue
            for dirpath, dirnames, filenames in os.walk(Path(top, e)):
                dirnames[:] = [d for d in dirnames if d not in HEAVY_DIRS]
                for name in filenames:
                    take(Path(dirpath, name).relative_to(top).as_posix())
        else:
            take(e)
    files = {}
    for _, rel in sorted(found, reverse=True)[:MAX_IGNORED_FILES]:
        try:
            files[rel] = hashlib.sha256(Path(top, rel).read_bytes()).hexdigest()
        except OSError:
            pass
    return files


def _untouched(path, since):
    """True when the file has not been changed or renamed since `since` (ctime, which a command cannot set)."""
    try:
        return path.stat().st_ctime < since - 0.1  # filesystem timestamps are coarse
    except OSError:
        return False


def _worktree_state(root, globs=()):
    """(toplevel, git dir, {"head": sha, "files": {path: hash}}) for the files git sees as changed, plus the ignored files
    that `globs` match (see _ignored_files), or None."""
    top = _git(root, "rev-parse", "--show-toplevel")
    if top.returncode:
        return None  # not a git repo: we cannot tell what a command changed
    top = top.stdout.strip()
    gitdir = Path(top, _git(root, "rev-parse", "--git-dir").stdout.strip())
    parts = _git(top, "status", "--porcelain", "-z", "--untracked-files=all").stdout.split("\0")
    files, i = {}, 0
    while i < len(parts):
        e = parts[i]
        i += 1
        if len(e) < 4:
            continue
        if "R" in e[:2] or "C" in e[:2]:
            i += 1  # -z lists the old name of a rename or copy next
        f = Path(top, e[3:])
        files[e[3:]] = hashlib.sha256(f.read_bytes()).hexdigest() if f.is_file() else "gone"
    ignored = _ignored_files(top, globs)
    files.update(ignored)
    return top, gitdir, {"head": _git(top, "rev-parse", "HEAD").stdout.strip(), "files": files, "ignored": list(ignored)}


def _command_hook(payload, cwd):
    """A shell command, or any tool that is not an edit tool, can write any file without the edit hooks seeing it. Instead of parsing the
    command, compare the files git sees as changed before and after it, and check the ones it touched."""
    root = _find_root(cwd)  # where the lock, rules and work item live; git paths below are relative to `top`
    try:
        globs = {g for r in core.load_rules(root) for g in r.applies_to}
    except ValueError:
        globs = set()  # a broken overlay: no ignored files are looked at, and the post-hook reports the problem as before
    state = _worktree_state(cwd, globs)
    if state is None:
        return 0
    top, gitdir, now = state
    # one snapshot per tool call: calls run in parallel
    call = hashlib.sha256(str(payload.get("tool_use_id") or "").encode()).hexdigest()[:24]
    snap = gitdir / "commonality-tool-snapshots" / f"{call}.json"
    if payload.get("hook_event_name") == "PreToolUse":
        # never blocks: the agent must be able to run `commonality init`. Also keep what each already-changed file violates,
        # so the post-hook can tell a violation the command added from one the file already had.
        counts, item = {}, None
        try:
            item = core.load_work_item(root)
            rules = core.load_rules(root)
            for q in now["files"]:
                rel = _rel(root, Path(top) / q)
                if _scoped(rel):
                    try:
                        counts[q] = _counts(core.check_text(rules, rel, core.read_source(Path(top) / q), item and item["kind"]))
                    except (FileNotFoundError, IsADirectoryError):
                        pass
        except ValueError:
            counts = {}  # a broken overlay: the post-hook holds the whole file to the rules, as before
        snap.parent.mkdir(exist_ok=True)
        for old_snap in snap.parent.glob("*.json"):  # a denied call never reaches the post-hook
            if old_snap.stat().st_mtime < time.time() - 86400:
                old_snap.unlink(missing_ok=True)
        item = item and {k: item[k] for k in ("id", "kind", "scope") if k in item}  # for a command that removes it
        protected = _protected_prefixes(root)
        settings = {p: _read_if_there(Path(root) / p) for p in (SETTINGS, LOCAL_SETTINGS)}
        if os.environ.get("COMMONALITY_HOOKS") == "warn":
            settings = {}  # a person started the session without enforcement: leave their files alone
        snap.write_text(json.dumps({**now, "counts": counts, "item": item, "time": time.time(), "settings": settings,
                                    "protected": protected and {"prefixes": protected, "files": _protected_files(root, protected)}}))
        return 0
    try:
        before = json.loads(snap.read_text())
    except (FileNotFoundError, ValueError):
        return 0
    snap.unlink(missing_ok=True)
    # first, so nothing that fails below can leave the hooks off. Compared with what the files held before the call, not
    # with git: the local file is ignored and settings.json may be untracked
    restored = _restore_settings(root, gitdir, before.get("settings") or {})
    changed = {p for p, h in now["files"].items() if before["files"].get(p) != h}
    # an ignored file can enter the scanned set without the command touching it (another one was deleted, under the cap)
    changed -= {p for p in now["ignored"] if p not in before["files"] and _untouched(Path(top, p), before.get("time", 0))}
    if before["head"] and now["head"] != before["head"]:  # the command committed: its files are clean now
        changed |= set(_git(top, "diff", "--name-only", "-z", before["head"], now["head"]).stdout.split("\0")) - {""}
    toprel = {_rel(root, Path(top) / p): p for p in changed}
    changed = [p for p in sorted(toprel) if _scoped(p)]
    item = core.load_work_item(root) or before.get("item")  # a command cannot lift its own scope by removing the file
    rules = core.load_rules(root)
    kind = item and item["kind"]
    lines = [pr for p in changed if (pr := core.scope_problem(item, p))]
    lines += restored
    if was := before.get("protected"):  # recorded before the call, so the call cannot switch the protection off first
        have = _protected_files(root, was["prefixes"])
        lines += [f"{p}: protect_overlay is set, so only a person changes this; restore it and ask the user"
                  for p in sorted(set(was["files"]) | set(have)) if was["files"].get(p) != have.get(p)]
    found = list(_violations(root, rules, changed, kind))
    old = set()  # (file, rule id) the file already violated before the command, and not by more findings now
    for p in changed:
        q = toprel[p]
        if q in before["files"]:  # already changed before the command: its violations were recorded by the pre-hook
            prior = (before.get("counts") or {}).get(q)
        elif before["head"] and (was := subprocess.run(["git", "-C", str(top), "show", f"{before['head']}:{q}"], capture_output=True)).returncode == 0:
            prior = _counts(core.check_text(rules, p, core.decode(was.stdout), kind))  # unchanged since the last commit
        else:
            prior = {}  # a new file has no "before": all its violations count
        if prior is not None:
            old |= {(p, rid) for rid in _preexisting(prior, _counts((r, d) for f, r, d in found if f == p))}
    blocking = lines + [_fmt(*v) for v in found if v[1].severity == "block" and (v[0], v[1].id) not in old]
    if blocking:
        by = "A shell command" if payload.get("tool_name") == "Bash" else f"The {payload.get('tool_name')} call"
        print(f"{by} changed files that break the active rules or work item. "
              "They are already written; fix them:\n" + "\n".join(blocking), file=sys.stderr)
        return 2
    if found:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": payload.get("hook_event_name"), "additionalContext": "\n".join(
            _fmt(*v) + (" [already in the file before this command; not blocked here, CI still fails on it]" if (v[0], v[1].id) in old else "")
            for v in found)}}))
    return 0


def _edited_paths(tool_input, root, cwd):
    """The edited file as a path relative to the repo root (a relative file_path is relative to cwd)."""
    return [_rel(root, tool_input["file_path"], cwd)] if tool_input.get("file_path") else []


def _config_edit(payload, root, cwd):
    """True for an edit of commonality.toml or a file in its rules directory: the way to fix a broken overlay or rule."""
    tool_input = payload.get("tool_input", {})
    if payload.get("tool_name") not in EDIT_TOOLS or not tool_input.get("file_path"):
        return False
    rel = _rel(root, tool_input["file_path"], cwd)
    if rel == core.OVERLAY:
        return True
    try:
        team = tomllib.loads((Path(root) / core.OVERLAY).read_text()).get("rules_dir")
    except (OSError, ValueError):
        return False
    return bool(team) and isinstance(team, str) and rel.startswith(team.rstrip("/") + "/") and rel.endswith(".toml")


def cmd_hook(args=()):
    payload, other = json.load(sys.stdin), list(args) == ["other"]
    if os.environ.get("COMMONALITY_HOOKS") == "warn":
        return _warn_only(payload, other)
    return _run_hook(payload, other)


def _warn_only(payload, other):
    """COMMONALITY_HOOKS=warn: run the checks, never block. A refusal before an edit is let through with a note;
    one after a write is passed to the agent as context. For a person who is locked out, set in the environment
    Claude Code starts in (a session cannot set it for its own hooks)."""
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        code = _run_hook(payload, other)
    text = err.getvalue().strip()
    if code != 2:
        if text:
            print(text, file=sys.stderr)
        return code
    note = f"commonality (COMMONALITY_HOOKS=warn, not blocking): {text}"
    if str(payload.get("hook_event_name")).startswith("PostToolUse"):
        print(json.dumps({"hookSpecificOutput": {"hookEventName": payload["hook_event_name"], "additionalContext": note}}))
    else:
        print(note, file=sys.stderr)
    return 0


def _run_hook(payload, other):
    try:
        return _hook(payload, other)
    except (ValueError, OSError, subprocess.CalledProcessError) as e:
        # A traceback exits 1, which does not block, so a broken rule or overlay would silently turn
        # enforcement off. Block instead, except before a shell command (`commonality init` must still run) or any other
        # tool that is not an edit tool.
        if payload.get("tool_name") not in EDIT_TOOLS and payload.get("hook_event_name") == "PreToolUse":
            return 0
        cwd = Path(payload.get("cwd") or Path.cwd())
        if payload.get("hook_event_name") == "PreToolUse" and _config_edit(payload, _find_root(cwd), cwd):
            return 0  # fixing the overlay or a rule file is the way out; it is checked again after
        print(f"commonality: {e}\nThe rules cannot be loaded, so edits are blocked until this is fixed. "
              f"You can edit commonality.toml or a file in its rules directory to fix it, then run `commonality init`. "
              f"A person can also run `commonality check` in a terminal, or start Claude Code with "
              f"COMMONALITY_HOOKS=warn to run without enforcement.", file=sys.stderr)
        return 2


def _hook(payload, other=False):
    cwd = Path(payload.get("cwd") or Path.cwd())
    root = _find_root(cwd)  # the agent may have cd-ed into a subdirectory
    if other:  # the every-tool entry: the first entry already covers the edit tools and Bash
        if payload.get("tool_name") in EDIT_TOOLS | READ_ONLY_TOOLS | {"Bash"}:
            return 0
        return _command_hook(payload, cwd)
    if payload.get("tool_name") == "Bash":
        return _command_hook(payload, cwd)
    if payload.get("tool_name") not in EDIT_TOOLS:
        return 0
    if payload.get("hook_event_name") == "PreToolUse":
        if prefixes := _protected_prefixes(root):
            for p in _edited_paths(payload.get("tool_input", {}), root, cwd):
                if _under(p, prefixes):
                    print(f"Edit not applied: {core.OVERLAY} sets protect_overlay = true, so only a person changes {p}. "
                          "Stop and tell the user what you would change and why.", file=sys.stderr)
                    return 2
        if problem := core.lock_problem(root):
            if _config_edit(payload, root, cwd):
                return 0  # the overlay and rule files are how the lock gets current; init may need them fixed first
            print(f"Edits are blocked until the rules are installed. {problem}", file=sys.stderr)
            return 2
        item = core.load_work_item(root)
        for p in _edited_paths(payload.get("tool_input", {}), root, cwd):
            if problem := core.scope_problem(item, p):
                print(f"Edit blocked by the active work item. {problem}", file=sys.stderr)
                return 2
        kind = item and item["kind"]
        rules = core.load_rules(root)
        blocked = []
        for p, text in _proposed(root, payload["tool_name"], payload.get("tool_input", {}), cwd):
            if p in (SETTINGS, LOCAL_SETTINGS) and (problem := _settings_lost(p, _read_or_empty(Path(root) / p), text)):
                print(f"Edit not applied: it would stop {p} from running commonality's hooks ({problem}). "
                      "Stop and ask the user: only a person should remove them.", file=sys.stderr)
                return 2
            snap = _edit_snapshot(root, p)
            found = list(core.check_text(rules, p, text, kind))
            try:
                before = _counts(core.check_text(rules, p, core.read_source(Path(root) / p), kind)) if snap else {}
            except (FileNotFoundError, IsADirectoryError):
                before = {}
            # an edit is refused for what it adds; a violation the file already had is passed on as context by the
            # post-edit check, and `commonality check` still fails on it in CI. Without a git dir there is nowhere
            # to keep the "before", so the whole file is held to the rules, as before.
            old = _preexisting(before, _counts(found))
            blocked += [_fmt(p, r, d) for r, d in found if r.severity == "block" and r.id not in old]
            if snap and not blocked:  # always (over)written, so a leftover from an edit that never ran cannot be reused
                snap.parent.mkdir(exist_ok=True)
                snap.write_text(json.dumps(before))
        if blocked:
            print("Edit not applied; it would break a blocking rule:\n" + "\n".join(blocked), file=sys.stderr)
            return 2
        return 0
    item = core.load_work_item(root)
    paths = _edited_paths(payload.get("tool_input", {}), root, cwd)
    before = {}
    for p in paths:  # consumed on every post-edit, so a snapshot is never applied to a later edit
        if snap := _edit_snapshot(root, p):
            try:
                before[p] = json.loads(snap.read_text())
            except (FileNotFoundError, ValueError):
                pass
            snap.unlink(missing_ok=True)
    found = list(_violations(root, core.load_rules(root), paths, item and item["kind"]))
    if not found:
        return 0
    lines = [_fmt(*v) for v in found]
    old = set()
    for p, prior in before.items():  # the pre-edit hook saw this file: only what the edit added blocks
        old |= {(p, rid) for rid in _preexisting(prior, _counts((r, d) for q, r, d in found if q == p))}
    blocking = [_fmt(*v) for v in found if v[1].severity == "block" and (v[0], v[1].id) not in old]
    if blocking:
        print("\n".join(blocking), file=sys.stderr)
        return 2
    if old:
        lines = [l + " [already in the file before this edit; not blocked here, CI still fails on it]" if (v[0], v[1].id) in old else l
                 for l, v in zip(lines, found)]
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                              "additionalContext": "\n".join(lines)}}))
    return 0


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):  # a file name the terminal cannot encode is escaped, not a crash
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    a = sys.argv[1:] if argv is None else argv
    debug = "--debug" in a
    a = [x for x in a if x != "--debug"]
    try:
        return _run(a)
    except (ValueError, OSError, subprocess.CalledProcessError) as e:  # ValueError covers bad TOML and JSON
        if debug:
            raise
        print(f"commonality: {getattr(e, 'stderr', None) or e}".rstrip(), file=sys.stderr)
        return 1


def _run(a):
    if a[:1] == ["init"]:
        return cmd_init()
    if a[:1] == ["check"]:
        return cmd_check(a[1:])
    if a[:1] == ["work"]:
        return cmd_work(a[1:])
    if a[:1] == ["hook"]:
        return cmd_hook(a[1:])
    print(__doc__)
    return 1
