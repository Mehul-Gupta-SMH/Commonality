"""commonality init | check [paths] | hook (called by the agent harness)."""
import json
import re
import subprocess
import sys
from pathlib import Path

from . import core

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit", "apply_patch"}
HOOK_CMD = "commonality hook"


def _violations(root, rules, paths):
    for p in paths:
        try:
            text = (Path(root) / p).read_text()
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            continue
        for rule, detail in core.check_text(rules, p, text):
            yield p, rule, detail


def _fmt(p, r, detail):
    return f"{p}: [{r.severity}] {r.id}: {r.message} ({detail})"


def cmd_check(paths):
    root = Path.cwd()
    paths = paths or subprocess.run(
        ["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True
    ).stdout.split()
    failed = False
    if problem := core.lock_problem(root):
        print(problem)
        failed = True
    for p, r, detail in _violations(root, core.load_rules(root), paths):
        print(_fmt(p, r, detail))
        failed |= r.severity == "block"
    return 1 if failed else 0


def cmd_init():
    root = Path.cwd()
    core.load_rules(root)  # fail early on a broken rule or overlay
    (root / core.LOCK).write_text(core.lock_hash(root) + "\n")
    f = root / ".claude" / "settings.json"
    f.parent.mkdir(exist_ok=True)
    settings = json.loads(f.read_text()) if f.exists() else {}
    for event in ("PreToolUse", "PostToolUse"):
        entries = settings.setdefault("hooks", {}).setdefault(event, [])
        if not any(HOOK_CMD in h["command"] for e in entries for h in e["hooks"]):
            entries.append({"matcher": "Edit|Write|MultiEdit|NotebookEdit",
                            "hooks": [{"type": "command", "command": HOOK_CMD}]})
    f.write_text(json.dumps(settings, indent=2) + "\n")
    print(f"wrote {core.LOCK} and Claude Code hooks in {f}; for Codex see README")
    return 0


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
        return 0
    found = list(_violations(root, core.load_rules(root), _edited_paths(payload.get("tool_input", {}))))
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
    if a[:1] == ["hook"]:
        return cmd_hook()
    print(__doc__)
    return 1
