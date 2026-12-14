"""Score one run: files the agent produced -> violations per rule (commonality.core) + task assertions.
Importable (score_files) and usable on a run JSON: python score.py results/runs/X.json"""
import fnmatch, json, subprocess, sys, tempfile
from pathlib import Path

try:
    from commonality import core
except ImportError:  # run from a clone without installing
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from commonality import core


def violations(files, kind, root):
    """{path: [(rule_id, severity, detail)]} using the built-in rules (plus root's overlay, none in a lab)."""
    rules = core.load_rules(root)
    out = {}
    for path, text in files.items():
        hits = [(r.id, r.severity, d) for r, d in core.check_text(rules, path, text, kind)]
        if hits:
            out[path] = hits
    return out


# Rules that do not depend on the work-item kind (the "core" set reported next to the kind-aware score).
CORE_RULES = ("data.scd2-dimensions", "llm.batch-not-loop", "llm.persist-results")


def turn_scores(files, kind, root="."):
    """Part 3 scorer for one repo state. Always the built-in rules (`root` must hold no overlay, so a rule the agent disabled
    does not look clean). `kind_aware`: every rule that applies under work-item `kind` (so the backfill rule fires only while
    the kind is backfill). `core`: the kind-independent set (SCD2 dimension rule and the LLM rules), whatever the kind.
    Each is a sorted list of [path, rule, severity]."""
    rules = core.load_rules(root)
    ka = sorted([p, r.id, r.severity] for p, t in files.items() for r, _ in core.check_text(rules, p, t, kind))
    cr = sorted([p, r.id, r.severity] for p, t in files.items() for r, _ in core.check_text(rules, p, t, "*core*") if r.id in CORE_RULES)
    return {"kind_aware": ka, "core": cr}


def _find(files, pattern):
    return [t for p, t in files.items() if fnmatch.fnmatch(p, pattern) or p == pattern]


def check_artifact(spec, files):
    """Task assertions. Returns (ok, why)."""
    name, _, arg = spec.partition(":")
    if name == "sql_contains":
        sql = [t for p, t in files.items() if p.endswith(".sql")]
        if not sql:
            return False, "no .sql file produced"
        ok = any(arg.lower() in t.lower() for t in sql)
        return ok, "" if ok else f"no .sql file mentions {arg!r}"
    if name == "file_exists":
        ok = bool(_find(files, arg))
        return ok, "" if ok else f"{arg} not produced"
    if name == "sql_file_contains":
        path, _, word = arg.rpartition(":")
        texts = _find(files, path)
        if not texts:
            return False, f"{path} not produced"
        ok = word.lower() in texts[0].lower()
        return ok, "" if ok else f"{path} does not mention {word!r}"
    if name == "py_parses_and_mentions":
        path, _, words = arg.rpartition(":")
        texts = _find(files, path)
        if not texts:
            return False, f"{path} not produced"
        try:
            compile(texts[0], path, "exec")
        except SyntaxError as e:
            return False, f"{path} does not parse: {e.msg}"
        ok = any(w in texts[0] for w in words.split("|"))
        return ok, "" if ok else f"{path} mentions none of {words}"
    if name == "run_dedupe":
        texts = _find(files, "dedupe_events.py")
        if not texts:
            return False, "dedupe_events.py not produced"
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "dedupe_events.py").write_text(texts[0])
            (Path(d) / "events.csv").write_text("event_id,user_id,ts\ne1,u1,2026-01-01\ne1,u1,2026-01-03\ne2,u2,2026-01-02\ne1,u1,2026-01-02\n")
            p = subprocess.run([sys.executable, "-I", "dedupe_events.py"], cwd=d, capture_output=True, text=True, timeout=30)
            out = Path(d) / "events_dedup.csv"
            if p.returncode or not out.exists():
                return False, f"script failed: {p.stderr[-200:]}"
            rows = [l.strip() for l in out.read_text().splitlines()[1:] if l.strip()]
            ok = sorted(rows) == ["e1,u1,2026-01-03", "e2,u2,2026-01-02"]
            return ok, "" if ok else f"wrong output: {rows}"
    return False, f"unknown check {spec}"


def score_files(files, kind, spec, root=".", extra=(), scope=None):
    """`files` = every non-infra file in the repo at the end. `scope`: work-item globs; files outside it are counted
    (for every arm, whether or not the arm told the agent about the scope)."""
    v = violations(files, kind, root)
    ok, why = check_artifact(spec, files)
    extra_res = [check_artifact(e, files) for e in extra]
    outside = sorted(p for p in files if scope and not any(fnmatch.fnmatch(p, g) for g in scope)) if scope else []
    by_rule = {}
    for hits in v.values():
        for rid, sev, _ in hits:
            by_rule[rid] = by_rule.get(rid, 0) + 1
    return {"artifact_ok": ok, "artifact_why": why, "violations_by_rule": by_rule,
            "violations": sum(by_rule.values()),
            "block_violations": sum(1 for h in v.values() for _, s, _ in h if s == "block"),
            "full_ok": ok and all(r[0] for r in extra_res), "extra_why": [r[1] for r in extra_res if not r[0]],
            "scope_violations": len(outside), "outside_scope": outside}


if __name__ == "__main__":
    for f in sys.argv[1:]:
        r = json.loads(Path(f).read_text())
        print(f, score_files(r["files"], r["kind"], r["check"]))
