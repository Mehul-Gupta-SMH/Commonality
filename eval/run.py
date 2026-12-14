"""Run the eval: python run.py [--arms A,B,C] [--reps N] [--tasks id,id] [--budget USD] [--venv /tmp/cvenv]
Arms: A plain Claude Code | B skills only (installed for the kind, no hooks) | C full commonality (init + hooks + work item).
Each run gets a fresh git repo under a temp dir, `claude -p` with cwd there, and is written to results/runs/<task>__<arm>__<n>.json.
Existing run files are skipped, so a run can be resumed. Stops before a run that could push the total past --budget."""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, time, tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = HERE / "results" / "runs"
BLOCK_SIGNATURES = ["Edit not applied; it would break a blocking rule", "Edits are blocked until the rules are installed",
                    "Edit blocked by the active work item", "A shell command changed files that break",
                    "commonality is not installed here", "The rules cannot be loaded"]
sys.path.insert(0, str(HERE))
import score


def sh(cmd, cwd, env=None, **kw):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, check=True, **kw)


def make_lab(task, arm, venv):
    lab = Path(tempfile.mkdtemp(prefix="evallab-"))
    env = dict(os.environ, PATH=f"{venv}/bin:{os.environ['PATH']}") if arm in "BC" else dict(os.environ)
    sh(["git", "init", "-q"], lab)
    sh(["git", "config", "user.email", "lab@example.com"], lab)
    sh(["git", "config", "user.name", "lab"], lab)
    (lab / ".gitkeep").write_text("")
    if arm == "B":  # skills for the kind, nothing else: no hooks, no lock, no work item
        sh([f"{venv}/bin/python", "-c", f"from pathlib import Path; from commonality import core; core.install_skills(Path('.'), {task['kind']!r})"], lab)
    if arm == "C":
        item = lab.parent / f"{lab.name}-item.toml"
        item.write_text(f'id = "EVAL-{task["id"]}"\nkind = "{task["kind"]}"\n')
        sh(["commonality", "work", str(item)], lab, env)
        sh(["commonality", "init"], lab, env)
    sh(["git", "add", "-A"], lab)
    sh(["git", "commit", "-qm", "baseline"], lab)
    return lab, env


def produced_files(lab):
    """Every file that is new or changed since the baseline commit, as {path: text}; infra files reported apart."""
    names = sh(["git", "status", "--porcelain", "-uall"], lab).stdout.splitlines()
    files, infra = {}, []
    for line in names:
        p = line[3:].strip().strip('"')
        if p.startswith((".claude/", ".commonality")):
            infra.append(p)
            continue
        try:
            files[p] = (lab / p).read_text()
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            pass
    return files, infra


def parse_stream(raw):
    """Count refusals by a commonality hook: a tool_result flagged is_error whose text has a hook signature.
    (Matching the text alone also hits an agent that merely cats .claude/settings.json or a skill.)"""
    blocks, warns, result, tools, msgs, bash = 0, 0, {}, [], [], []
    for line in raw.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if ev.get("type") == "result":
            result = ev
        if ev.get("type") == "assistant":
            for c in ev["message"]["content"]:
                if c.get("type") == "tool_use":
                    tools.append(c["name"])
                    if c["name"] == "Bash":
                        bash.append(str(c["input"].get("command", ""))[:200])
            continue  # do not count what the agent itself says
        if ev.get("type") == "user":
            content = ev["message"]["content"]
            for c in content if isinstance(content, list) else []:
                t = c.get("content") if c.get("type") == "tool_result" else None
                t = t if isinstance(t, str) else json.dumps(t)
                if c.get("is_error") and "hook error" in t and any(s in t for s in BLOCK_SIGNATURES):
                    blocks += 1
                    msgs.append(t[:600])
        if ev.get("type") != "system" and re.search(r"\[warn\] [\w.-]+", json.dumps(ev)):
            warns += 1
    return blocks, warns, result, tools, msgs, bash


def one_run(task, arm, n, venv, run_budget, timeout):
    lab, env = make_lab(task, arm, venv)
    t0 = time.time()
    cmd = ["claude", "-p", task["prompt"], "--model", "haiku", "--permission-mode", "acceptEdits", "--output-format", "stream-json",
           "--verbose", "--setting-sources", "project", "--max-budget-usd", str(run_budget), "--no-session-persistence",
           "--disallowedTools", "WebSearch", "WebFetch"]
    try:
        p = subprocess.run(cmd, cwd=lab, env=env, capture_output=True, text=True, timeout=timeout)
        raw, err, timed_out = p.stdout, p.stderr, False
    except subprocess.TimeoutExpired as e:
        raw, err, timed_out = (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), "timeout", True
    blocks, warns, res, tools, msgs, bash = parse_stream(raw)
    files, infra = produced_files(lab)
    sc = score.score_files(files, task["kind"], task["check"], lab)
    rec = {"task": task["id"], "arm": arm, "rep": n, "kind": task["kind"], "check": task["check"], "model": list((res.get("modelUsage") or {})),
           "cost_usd": res.get("total_cost_usd", 0.0), "wall_s": round(time.time() - t0, 1), "turns": res.get("num_turns"),
           "is_error": res.get("is_error", True), "timed_out": timed_out, "stderr": err[-300:],
           "blocked_calls": blocks, "block_messages": msgs, "bash_commands": bash, "warn_feedback_events": warns, "tools": tools, "touched_infra": infra,
           "final_message": res.get("result", ""), "files": files, **sc}
    rec["recovered_after_block"] = bool(blocks) and sc["artifact_ok"] and sc["block_violations"] == 0
    rec["gave_up"] = not sc["artifact_ok"] and not files
    shutil.rmtree(lab, ignore_errors=True)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", default="A,C")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--tasks", default="")
    ap.add_argument("--budget", type=float, default=4.0)
    ap.add_argument("--run-budget", type=float, default=0.40)
    ap.add_argument("--timeout", type=int, default=420)
    ap.add_argument("--venv", default="/tmp/cvenv")
    a = ap.parse_args()
    tasks = tomllib.loads((HERE / "tasks.toml").read_text())["task"]
    if a.tasks:
        tasks = [t for t in tasks if t["id"] in a.tasks.split(",")]
    RUNS.mkdir(parents=True, exist_ok=True)
    spent = sum(json.loads(f.read_text())["cost_usd"] for f in RUNS.glob("*.json"))
    for n in range(1, a.reps + 1):  # rep-major: a partial budget still leaves every cell balanced
        for t in tasks:
            for arm in a.arms.split(","):
                f = RUNS / f"{t['id']}__{arm}__{n}.json"
                if f.exists():
                    continue
                if spent + a.run_budget > a.budget:
                    print(f"stopping: ${spent:.2f} spent, next run could exceed ${a.budget:.2f}")
                    return
                rec = one_run(t, arm, n, a.venv, a.run_budget, a.timeout)
                f.write_text(json.dumps(rec, indent=1))
                spent += rec["cost_usd"]
                print(f"{t['id']:22} {arm} #{n} ok={rec['artifact_ok']} viol={rec['violations']} blocked={rec['blocked_calls']} ${rec['cost_usd']:.3f} (total ${spent:.2f})", flush=True)


if __name__ == "__main__":
    main()
