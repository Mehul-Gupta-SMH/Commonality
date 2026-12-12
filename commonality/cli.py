"""commonality init | check [paths] | work [FILE|--clear] | hook (called by the agent harness)."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from . import core

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit", "apply_patch"}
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


def _changed_files(root, base):
    out = subprocess.run(["git", "diff", "--name-only", f"{base}...HEAD"], cwd=root,
                         capture_output=True, text=True, check=True).stdout
    # installed skills are byte-checked against the package by the lock check, so they are not scoped
    return [p for p in out.split("\n")
            if p and p != core.LOCK and not p.startswith((".commonality/", core.SKILLS_DIR + "/"))]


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
        ours = [h for e in entries for h in e["hooks"] if HOOK in h["command"]]
        for h in ours:
            h["command"] = HOOK_CMD  # upgrade older installs in place
        if not ours:
            entries.append({"matcher": "Edit|Write|MultiEdit|NotebookEdit",
                            "hooks": [{"type": "command", "command": HOOK_CMD}]})
    f.write_text(json.dumps(settings, indent=2) + "\n")
    print(f"wrote {core.LOCK}, skills in {core.SKILLS_DIR}/ and Claude Code hooks in {f}; for Codex see README")
    return 0


def cmd_work(args):
    root = Path.cwd()
    f = root / core.WORK_ITEM
    if args == ["--clear"]:
        f.unlink(missing_ok=True)
        core.install_skills(root, None)
        print("no active work item")
    elif args:
        core.read_work_item(args[0])  # validate before activating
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


def _edited_paths(tool_input):
    if "file_path" in tool_input:
        return [tool_input["file_path"]]
    # shortcut: Codex apply_patch is parsed from its patch text, tool_input shape unverified
    return re.findall(r"^\*\*\* (?:Add|Update) File: (.+)$", tool_input.get("command", ""), re.M)


def cmd_hook():
    payload = json.load(sys.stdin)
    root = payload.get("cwd") or Path.cwd()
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
