"""Summarise results/runs/*.json into markdown tables (printed; results/tables.md is written too)."""
import json, tomllib
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
runs = [json.loads(f.read_text()) for f in sorted((HERE / "results" / "runs").glob("*.json"))]
tasks = [t["id"] for t in tomllib.loads((HERE / "tasks.toml").read_text())["task"]]
cell = defaultdict(list)
for r in runs:
    cell[r["task"], r["arm"]].append(r)
arms = sorted({r["arm"] for r in runs})


def agg(rs):
    n = len(rs)
    return (n, sum(r["artifact_ok"] for r in rs), sum(r["violations"] > 0 for r in rs), sum(r["block_violations"] > 0 for r in rs),
            sum(r["blocked_calls"] > 0 for r in rs), sum(r["recovered_after_block"] for r in rs),
            sum(r["cost_usd"] for r in rs) / n, sum(r["wall_s"] for r in rs) / n)


out = ["| task | arm | runs | artifact ok | runs with a violation | runs with a block-severity violation | runs with a blocked call | recovered after block | mean cost $ | mean wall s |",
       "|---|---|---|---|---|---|---|---|---|---|"]
for t in tasks:
    for a in arms:
        if cell[t, a]:
            n, ok, v, b, bl, rec, c, w = agg(cell[t, a])
            out.append(f"| {t} | {a} | {n} | {ok}/{n} | {v}/{n} | {b}/{n} | {bl}/{n} | {rec}/{bl} | {c:.4f} | {w:.0f} |")
out += ["", "Violations left in the final files, by rule (count of violations summed over runs):", "",
        "| task | arm | " + " | ".join(["rule: count"]) + " |", "|---|---|---|"]
for t in tasks:
    for a in arms:
        by = defaultdict(int)
        for r in cell[t, a]:
            for k, v in r["violations_by_rule"].items():
                by[k] += v
        if cell[t, a]:
            out.append(f"| {t} | {a} | " + (", ".join(f"{k}: {v}" for k, v in sorted(by.items())) or "none") + " |")
trap = [t for t in tasks if not t.startswith("ctl-")]
out += ["", "Pooled (trap tasks = all but `ctl-*`; controls = `ctl-*`):", "", "| group | arm | runs | artifact ok | runs with a violation | total cost $ |", "|---|---|---|---|---|---|"]
for name, ts in (("trap tasks", trap), ("controls", [t for t in tasks if t.startswith("ctl-")])):
    for a in arms:
        rs = [r for t in ts for r in cell[t, a]]
        if rs:
            out.append(f"| {name} | {a} | {len(rs)} | {sum(r['artifact_ok'] for r in rs)}/{len(rs)} | {sum(r['violations'] > 0 for r in rs)}/{len(rs)} | {sum(r['cost_usd'] for r in rs):.2f} |")
out.append(f"\nTotal: {len(runs)} runs, ${sum(r['cost_usd'] for r in runs):.2f}.")
text = "\n".join(out)
(HERE / "results" / "tables.md").write_text(text + "\n")
print(text)
