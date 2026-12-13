"""commonality init | check [paths] | work [FILE|--clear] | hook (called by the agent harness). Add --debug for tracebacks."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

from . import core

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
MATCHER = "Edit|Write|MultiEdit|NotebookEdit|Bash"
HOOK = "commonality hook"
# Fails closed: a missing install would otherwise make the hook a silent no-op (exit 127 does not block).
HOOK_CMD = ('command -v commonality >/dev/null 2>&1 || { echo "commonality is not installed here, so its rules are '
            'not enforced: install it, or remove its hooks from .claude/settings.json" >&2; exit 2; }; ' + HOOK)


def _violations(root, rules, paths, kind=None):
    for p in paths:
        try:
            text = (Path(root) / p).read_text()
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            continue
        for rule, detail in core.check_text(rules, p, text, kind):
            yield p, rule, detail


def _fmt(p, r, detail):
    return f"{p}: [{r.severity}] {r.id}: {r.message} ({detail})"


def _scoped(p):
    """False for files commonality itself writes: the lock, the work item, installed skills (byte-checked by the lock)."""
    return p != core.LOCK and not p.startswith((".commonality/", core.SKILLS_DIR + "/"))


def _changed_files(root, base):
    out = subprocess.run(["git", "diff", "--name-only", f"{base}...HEAD"], cwd=root,
                         capture_output=True, text=True, check=True).stdout
    return [p for p in out.split("\n") if p and _scoped(p)]


def _base_work_item(root, base):
    """The work item committed on `base`, or None if there is none (or it is unreadable)."""
    r = subprocess.run(["git", "show", f"{base}:{core.WORK_ITEM}"], cwd=root, capture_output=True, text=True)
    try:
        return core.parse_work_item(r.stdout) if r.returncode == 0 else None
    except ValueError:
        return None


def cmd_check(args):
    root = Path.cwd()
    base = None
    if args[:1] == ["--base"]:
        if len(args) < 2:
            print("--base needs a git ref")
            return 1
        base, args = args[1], args[2:]
    paths = args or subprocess.run(
        ["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True
    ).stdout.split()
    failed = False
    if problem := core.lock_problem(root):
        print(problem)
        failed = True
    item = core.load_work_item(root)
    if base and item:
        pinned = _base_work_item(root, base)
        if pinned and pinned["id"] == item["id"]:  # same ticket already active on base: base wins
            if any(pinned.get(k) != item.get(k) for k in ("kind", "scope")):
                print(f"work item {item['id']}: kind or scope changed on this branch; "
                      f"it is pinned to {base} (kind={pinned['kind']}, scope={pinned.get('scope', 'any')})")
                failed = True
            item = pinned
        if item.get("scope"):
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
    for p, r, detail in _violations(root, core.load_rules(root), paths, item and item["kind"]):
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
    for event in ("PreToolUse", "PostToolUse"):
        entries = settings.setdefault("hooks", {}).setdefault(event, [])
        ours = [(e, h) for e in entries for h in e["hooks"] if HOOK in h["command"]]
        for e, h in ours:  # upgrade older installs in place
            h["command"], e["matcher"] = HOOK_CMD, MATCHER
        if not ours:
            entries.append({"matcher": MATCHER, "hooks": [{"type": "command", "command": HOOK_CMD}]})
    f.write_text(json.dumps(settings, indent=2) + "\n")
    print(f"wrote {core.LOCK}, skills in {core.SKILLS_DIR}/ and Claude Code hooks in {f}")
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


def _rel(root, p):
    """`p` relative to the repo root when it is an absolute path inside it."""
    if not Path(p).is_absolute():
        return Path(p).as_posix()
    try:
        return Path(p).resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return Path(p).as_posix()


def _proposed(root, tool, ti):
    """Yield (path, text) for the file as it would be after this Write/Edit/MultiEdit, if we can tell."""
    p = ti.get("file_path")
    if not p:
        return
    if tool == "Write":
        yield p, ti.get("content", "")
    elif tool in ("Edit", "MultiEdit"):
        try:
            text = (Path(root) / p).read_text()
        except (FileNotFoundError, UnicodeDecodeError, IsADirectoryError):
            return
        for e in ti.get("edits", []) if tool == "MultiEdit" else [ti]:
            old, new = e.get("old_string"), e.get("new_string")
            if not old or new is None or old not in text:
                return  # cannot tell what this would produce; the post-edit check still runs
            text = text.replace(old, new) if e.get("replace_all") else text.replace(old, new, 1)
        yield p, text


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def _worktree_state(root):
    """(toplevel, git dir, {"head": sha, "files": {path: hash}}) for the files git sees as changed, or None."""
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
    return top, gitdir, {"head": _git(top, "rev-parse", "HEAD").stdout.strip(), "files": files}


def _bash_hook(payload, root):
    """A shell command can write any file without the edit hooks seeing it. Instead of parsing the
    command, compare the files git sees as changed before and after it, and check the ones it touched."""
    state = _worktree_state(root)
    if state is None:
        return 0
    top, gitdir, now = state
    snap = gitdir / "commonality-bash-snapshot.json"
    if payload.get("hook_event_name") == "PreToolUse":
        snap.write_text(json.dumps(now))  # never blocks: the agent must be able to run `commonality init`
        return 0
    try:
        before = json.loads(snap.read_text())
    except (FileNotFoundError, ValueError):
        return 0
    snap.unlink(missing_ok=True)
    changed = {p for p, h in now["files"].items() if before["files"].get(p) != h}
    if before["head"] and now["head"] != before["head"]:  # the command committed: its files are clean now
        changed |= set(_git(top, "diff", "--name-only", before["head"], now["head"]).stdout.split("\n")) - {""}
    changed = sorted(p for p in changed if _scoped(p))
    item = core.load_work_item(top)
    lines = [pr for p in changed if (pr := core.scope_problem(item, p))]
    found = list(_violations(top, core.load_rules(top), changed, item and item["kind"]))
    blocking = lines + [_fmt(*v) for v in found if v[1].severity == "block"]
    if blocking:
        print("A shell command changed files that break the active rules or work item. "
              "They are already written; fix them:\n" + "\n".join(blocking), file=sys.stderr)
        return 2
    if found:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                                  "additionalContext": "\n".join(_fmt(*v) for v in found)}}))
    return 0


def _edited_paths(tool_input):
    return [tool_input["file_path"]] if "file_path" in tool_input else []


def cmd_hook():
    payload = json.load(sys.stdin)
    try:
        return _hook(payload)
    except (ValueError, OSError, subprocess.CalledProcessError) as e:
        # A traceback exits 1, which does not block, so a broken rule or overlay would silently turn
        # enforcement off. Block instead, except before a shell command: `commonality init` must still run.
        if payload.get("tool_name") == "Bash" and payload.get("hook_event_name") == "PreToolUse":
            return 0
        print(f"commonality: {e}\nThe rules cannot be loaded, so edits are blocked until this is fixed "
              f"(run `commonality check` in a terminal).", file=sys.stderr)
        return 2


def _hook(payload):
    root = payload.get("cwd") or Path.cwd()
    if payload.get("tool_name") == "Bash":
        return _bash_hook(payload, root)
    if payload.get("tool_name") not in EDIT_TOOLS:
        return 0
    if payload.get("hook_event_name") == "PreToolUse":
        if problem := core.lock_problem(root):
            print(f"Edits are blocked until the rules are installed. {problem}", file=sys.stderr)
            return 2
        item = core.load_work_item(root)
        for p in _edited_paths(payload.get("tool_input", {})):
            if problem := core.scope_problem(item, _rel(root, p)):
                print(f"Edit blocked by the active work item. {problem}", file=sys.stderr)
                return 2
        kind = item and item["kind"]
        rules = core.load_rules(root)
        blocked = [_fmt(p, r, d) for p, text in _proposed(root, payload["tool_name"], payload.get("tool_input", {}))
                   for r, d in core.check_text(rules, p, text, kind) if r.severity == "block"]
        if blocked:
            print("Edit not applied; it would break a blocking rule:\n" + "\n".join(blocked), file=sys.stderr)
            return 2
        return 0
    item = core.load_work_item(root)
    found = list(_violations(root, core.load_rules(root), _edited_paths(payload.get("tool_input", {})),
                             item and item["kind"]))
    if not found:
        return 0
    lines = [_fmt(*v) for v in found]
    if any(r.severity == "block" for _, r, _ in found):
        print("\n".join(lines), file=sys.stderr)
        return 2
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                              "additionalContext": "\n".join(lines)}}))
    return 0


def main(argv=None):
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
        return cmd_hook()
    print(__doc__)
    return 1
