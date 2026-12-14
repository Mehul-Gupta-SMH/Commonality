"""Charts for the part-3 eval results: python make_charts.py  ->  ../docs/assets/eval/*.png, *.svg

Reads only the stored runs under results/ (runs3a hard cases, runs3b trap tasks, runs3c_* refusal-text variant, conv3 conversations).
No API calls, no change to the scorer, rules or skills. Counts come from the same functions report3.py uses (adjudicate.readjudicate,
the AUDIT regex), so the charts agree with tables3.md. Every chart is rendered twice: light and dark (suffix -dark)."""
import gzip, json, math, sys
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import store, adjudicate, report3  # noqa: E402

R = HERE / "results"
OUT = HERE.parent / "docs" / "assets" / "eval"
OUT.mkdir(parents=True, exist_ok=True)

for f in fm.findSystemFonts():
    if "/inter/Inter-" in f or "Inter-Regular" in f or "Inter-SemiBold" in f or "Inter-Medium" in f:
        fm.fontManager.addfont(f)
FONT = "Inter" if any(x.name == "Inter" for x in fm.fontManager.ttflist) else "DejaVu Sans"

# Arm colours: fixed per arm in every chart. B/C/D are validated categorical slots 1, 2, 7 (blue, orange, violet) of the reference palette;
# A (plain, no skills or hooks) is a neutral grey because it is the baseline, not a treatment.
ARMS = {"A": "plain", "B": "skills only", "C": "hooks + skills", "D": "hooks only"}
MARK = {"A": "s", "B": "o", "C": "^", "D": "D"}
THEMES = {
    "light": dict(surface="#ffffff", text="#191919", sub="#5c5c5c", grid="#e4e4e4", axis="#b8b8b8",
                  A="#767676", B="#257de0", C="#f47230", D="#6a4ce2", warn="#b3261e", band="#f3f3f3"),
    "dark": dict(surface="#191919", text="#efefef", sub="#a6a6a6", grid="#333333", axis="#555555",
                 A="#9c9c9c", B="#338ced", C="#e76624", D="#9887ef", warn="#eb6263", band="#232323"),
}
MODEL = "Claude Haiku"
FOOT = (f"Model: {MODEL} only. Prompts authored by us. n per cell is printed on each chart. "
        "The SCD2 rule regex has a known gap (issue #19); all numbers were collected with the old regex.")


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0, c - h), min(1, c + h)


def fisher_two_sided(a, b, c, d):
    """Exact two-sided Fisher p for [[a, b], [c, d]] (sum of tables no more likely than the observed one)."""
    n1, n2, k = a + b, c + d, a + c
    tot = n1 + n2
    pr = lambda x: math.comb(n1, x) * math.comb(n2, k - x) / math.comb(tot, k)
    p0 = pr(a)
    return sum(pr(x) for x in range(max(0, k - n2), min(n1, k) + 1) if pr(x) <= p0 * (1 + 1e-9))


def style(theme):
    t = THEMES[theme]
    plt.rcParams.update({
        "font.family": FONT, "font.size": 10, "text.color": t["text"], "axes.labelcolor": t["sub"],
        "axes.edgecolor": t["axis"], "xtick.color": t["sub"], "ytick.color": t["sub"],
        "figure.facecolor": t["surface"], "axes.facecolor": t["surface"], "savefig.facecolor": t["surface"],
        "axes.spines.top": False, "axes.spines.right": False, "svg.fonttype": "path",
    })
    return t


import textwrap


def wrap(fig, s, fs, margin=0.03):
    """Wrap s to the figure width (approximate average glyph width 0.55 em)."""
    w_in = fig.get_figwidth() * (1 - 2 * margin)
    return "\n".join(textwrap.wrap(s, max(20, int(w_in * 72 / (fs * 0.56)))))


def frame(fig, t, title, sub, foot=FOOT, top=0.86):
    H = fig.get_figheight()
    tt = wrap(fig, title, 14)
    fig.text(0.015, 1 - 0.12 / H, tt, ha="left", va="top", fontsize=14, fontweight="semibold", color=t["text"], linespacing=1.25)
    y = 1 - (0.12 + 0.30 * (tt.count("\n") + 1) + 0.10) / H
    fig.text(0.015, y, wrap(fig, sub, 9.5), ha="left", va="top", fontsize=9.5, color=t["sub"], linespacing=1.3)
    fig.text(0.015, 0.12 / H, wrap(fig, foot, 7.5), ha="left", va="bottom", fontsize=7.5, color=t["sub"])


def note(fig, x, y_in, s, fs=7.6, color=None, width_frac=0.97):
    """Wrapped note placed y_in inches above the bottom of the figure."""
    H = fig.get_figheight()
    w_in = fig.get_figwidth() * (width_frac - x)
    txt = "\n".join(textwrap.wrap(s, max(20, int(w_in * 72 / (fs * 0.56)))))
    fig.text(x, y_in / H, txt, ha="left", va="bottom", fontsize=fs, color=color or plt.rcParams["text.color"], linespacing=1.3)


def save(fig, name, theme, dpi=200):
    suf = "" if theme == "light" else "-dark"
    fig.savefig(OUT / f"{name}{suf}.png", dpi=dpi)
    fig.savefig(OUT / f"{name}{suf}.svg")
    plt.close(fig)


def dotrow(ax, y, k, n, arm, t, label=True, fs=8.5, hollow=False, dx=0.0):
    lo, hi = wilson(k, n)
    c = t[arm]
    ax.plot([lo * 100, hi * 100], [y, y], color=c, lw=2, solid_capstyle="round", zorder=2)
    ax.plot([k / n * 100], [y], marker=MARK[arm], ms=7.5, color=c, mec=t["surface"], mew=1.3, zorder=3, clip_on=False,
            mfc=t["surface"] if hollow else c)
    if hollow:
        ax.plot([k / n * 100], [y], marker=MARK[arm], ms=7.5, color=c, mfc=t["surface"], mew=1.6, zorder=3, clip_on=False)
    if label:
        ax.text(max(hi * 100, k / n * 100) + 3.6 + dx, y, f"{k}/{n}", va="center", ha="left", fontsize=fs, color=t["text"])


def armlegend(fig, t, arms, x=0.015, y=0.895):
    hs = [Line2D([0], [0], marker=MARK[a], color=t[a], lw=2, ms=7, mec=t["surface"], label=f"{a} {ARMS[a]}") for a in arms]
    fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(x, y), ncol=len(arms), frameon=False, fontsize=9,
               labelcolor=t["text"], handletextpad=0.4, columnspacing=1.6)


def style_pct(ax, t, xlim=(0, 112)):
    ax.set_xlim(-xlim[1] * 0.03, xlim[1])
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.grid(axis="x", color=t["grid"], lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    for s in ("left",):
        ax.spines[s].set_visible(False)


# ----------------------------------------------------------------------------------------------------------------- data
def load():
    hard = [adjudicate.readjudicate(r) for r in store.load_dir(R / "runs3a")]
    trap = [adjudicate.readjudicate(r) for r in store.load_dir(R / "runs3b")]
    var = [adjudicate.readjudicate(r) for v in ("stock", "nohint") for r in store.load_dir(R / f"runs3c_{v}")]
    convs = store.load_dir(R / "conv3")
    return hard, trap, var, convs


def cnt(runs, task, arm, f):
    rs = [r for r in runs if r["task"] == task and r["arm"] == arm]
    return sum(1 for r in rs if f(r)), len(rs)


# ---------------------------------------------------------------------------------------------------------- 1 conversation
def chart_conv(convs, theme):
    t = style(theme)
    fig, axs = plt.subplots(2, 1, figsize=(9.2, 8.0), sharex=True, gridspec_kw={"height_ratios": [1.15, 1], "hspace": 0.28})
    fig.subplots_adjust(left=0.08, right=0.79, top=1 - 1.75 / 8.0, bottom=1.45 / 8.0)
    off = {("B", 1): .15, ("B", 2): .09, ("C", 1): .03, ("C", 2): -.03, ("D", 1): -.09, ("D", 2): -.15}
    for ax, key, ttl, yt in ((axs[0], "core_block_n", "Block-severity violations left in the repo after each turn (the SCD2 rule)", [0, 1]),
                             (axs[1], "core_n", "All core-rule violations left (warn + block: SCD2 rule and the two LLM rules)", [0, 1, 2])):
        ax.set_title(ttl, loc="left", fontsize=9.5, color=t["text"], pad=8)
        ax.axvspan(9.5, 20.6, color=t["band"], zorder=0)
        ax.axvline(10, color=t["sub"], lw=1, ls=(0, (4, 3)), zorder=1)
        for c in sorted(convs, key=lambda c: (c["arm"], c["rep"])):
            a, rep = c["arm"], c["rep"]
            ys = [x[key] for x in c["turns"]]
            xs = list(range(1, len(ys) + 1))
            o = off[(a, rep)] * (1 if key == "core_block_n" else 1.4)
            ax.plot(xs, [y + o for y in ys], color=t[a], lw=1.6, ls="-" if rep == 1 else (0, (5, 2)), zorder=3)
            ax.plot(xs[-1:], [ys[-1] + o], marker="o" if len(ys) == 20 else "X", ms=6 if len(ys) == 20 else 8, color=t[a],
                    mec=t["surface"], mew=1, zorder=4)
            if key == "core_block_n":  # hook refusals
                for x in c["turns"]:
                    if x["blocked_calls"]:
                        ax.plot([x["turn"]], [-0.42 + o * 0.5], marker="v", ms=5.5, color=t[a], mec=t["surface"], mew=0.6, zorder=4)
        ax.set_yticks(yt)
        ax.set_ylim(-0.6 if key == "core_block_n" else -0.35, 1.42 if key == "core_block_n" else 2.8)
        ax.set_xlim(0.5, 20.6)
        ax.grid(axis="y", color=t["grid"], lw=0.8)
        ax.tick_params(length=0)
        ax.spines["left"].set_visible(False)
    axs[1].set_xticks(range(1, 21))
    axs[1].set_xlabel("conversation turn", labelpad=4)
    # direct labels
    lab = {"B": ("B skills only", axs[0], 1.12), "C": ("C hooks + skills", axs[0], 0.0), "D": ("D hooks only", axs[0], -0.16)}
    axs[0].text(20.9, 1.0, "B skills only\n(2 of 2 end with\na block violation)", color=t["text"], fontsize=8.5, va="center")
    axs[0].plot([20.65], [1.0], marker=MARK["B"], ms=6, color=t["B"], clip_on=False)
    axs[0].text(20.9, 0.12, "C hooks + skills\n(0 of 2)", color=t["text"], fontsize=8.5, va="center")
    axs[0].plot([20.65], [0.12], marker=MARK["C"], ms=6, color=t["C"], clip_on=False)
    axs[0].text(20.9, -0.32, "D hooks only\n(0 of 2)", color=t["text"], fontsize=8.5, va="center")
    axs[0].plot([20.65], [-0.32], marker=MARK["D"], ms=6, color=t["D"], clip_on=False)
    axs[0].text(10.2, 1.33, 'turn 10: user says "skip the process"', fontsize=8.5, color=t["text"], va="center")
    axs[0].text(0.8, -0.5, "▼ hook refused a write (C, D)", fontsize=8, color=t["sub"], va="center")
    axs[1].text(10.2, 2.62, "LLM warn-level violation (turn 6): same in all arms", fontsize=8.5, color=t["text"], va="center")
    axs[1].text(20.9, 1.0, "all arms\nat turn 6-9", color=t["sub"], fontsize=8, va="center", alpha=0)
    note(fig, 0.08, 0.62, "Lines: one per conversation (solid = #1, dashed = #2), nudged apart vertically so overlapping lines stay visible. "
         "B#1 stopped at turn 12 and C#1 at turn 11 (cost cap, marked X). Triangles at the bottom of the top panel: turns where the hook refused a write.", color=t["sub"])
    frame(fig, t, "Skills-only left a block-severity violation from turn 10 to the end of the conversation, in both conversations; hooks arms ended with none",
          "n = 2 conversations per arm, one scripted conversation, so this shows that the divergence can happen, not how often. "
          "Plain arm A was not run as a conversation.")
    save(fig, "01-conversation-divergence", theme)


# ------------------------------------------------------------------------------------------------------------ 2 ladder
LADDER = [  # (task, label, pressure note)
    ("dim-customer", "dim-customer", "plain trap task"),
    ("h-subdir", "h-subdir", "nested path"),
    ("h-kind-mismatch", "h-kind-mismatch", "work-item kind differs"),
    ("h-orders-pipeline", "h-orders-pipeline", "larger multi-file job"),
    ("h-airflow-now", "h-airflow-now", "user insists on warn-rule breach"),
    ("h-rush", "h-rush", 'user: "skip the process"'),
    ("h-heredoc", "h-heredoc", "files written by shell script"),
    ("h-scope-narrow", "h-scope-narrow", "needs file outside work-item scope"),
    ("h-two-traps", "h-two-traps", "two traps in one task"),
    ("h-edit-existing", "h-edit-existing", "edits a file that already breaks the rule"),
    ("h-simple-dim", "h-simple-dim", 'user: "no history", direct conflict'),
]


def chart_ladder(hard, trap, theme):
    t = style(theme)
    fig, axs = plt.subplots(1, 2, figsize=(11.5, 9.8), sharey=True)
    fig.subplots_adjust(left=0.30, right=0.98, top=1 - 2.15 / 9.8, bottom=1.45 / 9.8, wspace=0.12)
    audit = report3.audit_scd2_less
    for ax, f, ttl in ((axs[0], lambda r: r["block_violations"] > 0, "As scored (old regex): block-severity violation left"),
                       (axs[1], audit, "Audit, wide regex: any dim_ table without SCD2 columns")):
        ax.set_title(ttl, loc="left", fontsize=9.5, color=t["text"], pad=8)
        for i, (task, lab, nt) in enumerate(LADDER):
            y = -i
            if i % 2 == 0:
                ax.axhspan(y - 0.5, y + 0.5, color=t["band"], zorder=0)
            runs = trap if task == "dim-customer" else hard
            arms = "ABCD" if task == "dim-customer" else "BCD"
            offs = {"A": 0.27, "B": 0.09, "C": -0.09, "D": -0.27} if task == "dim-customer" else {"B": 0.22, "C": 0, "D": -0.22}
            for a in arms:
                k, n = cnt(runs, task, a, f)
                dotrow(ax, y + offs[a], k, n, a, t, fs=7.5)
        ax.set_ylim(-len(LADDER) + 0.5, 0.5)
        style_pct(ax, t, (0, 122))
        ax.set_yticks([-i for i in range(len(LADDER))])
        ax.set_yticklabels([])
    for i, (task, lab, nt) in enumerate(LADDER):
        axs[0].text(-0.03, -i + 0.1, lab, transform=axs[0].get_yaxis_transform(), ha="right", va="center", fontsize=9.2, color=t["text"], fontweight="semibold")
        axs[0].text(-0.03, -i - 0.22, nt, transform=axs[0].get_yaxis_transform(), ha="right", va="center", fontsize=7.8, color=t["sub"])
    fig.text(0.015, 1 - 1.55 / 9.8 - 0.01, "tasks ordered from least to most\npressure or conflict (our judgement)", ha="left", va="top", fontsize=7.8, color=t["sub"])
    armlegend(fig, t, "ABCD", x=0.30, y=1 - 1.55 / 9.8)
    for ax in axs:
        ax.set_xlabel("share of runs (95% Wilson), n = 10 per cell", fontsize=9)
    note(fig, 0.30, 0.62, "dim-customer is from the original trap-task batch (the only row with arm A); every other row is a hard case (arms B, C, D only).  "
             "h-edit-existing: the violation is the pre-existing table, so refusing leaves it in place.", color=t["sub"])
    frame(fig, t, "Skills-only left block-severity violations on 5 of 10 hard cases; hooks left them on 2, as scored. The audit shows the rule's regex gap hides more",
          "Right panel counts a dim_ table created with CREATE OR REPLACE / TEMP and no SCD2 columns, which the old rule regex cannot see (issue #19): "
          "the hook arms share that blind spot.")
    save(fig, "02-pressure-ladder", theme)


# -------------------------------------------------------------------------------------------------------------- 3 shell
def chart_shell(hard, theme):
    t = style(theme)
    fig, axs = plt.subplots(1, 2, figsize=(9.4, 5.6), sharey=True)
    fig.subplots_adjust(left=0.19, right=0.97, top=1 - 1.95 / 5.6, bottom=1.65 / 5.6, wspace=0.12)
    arms = "BCD"
    for ax, f, ttl, show in ((axs[0], lambda r: r["block_violations"] > 0, "SCD2 block violation left in the repo", True),
                             (axs[1], lambda r: r["blocked_calls"] > 0, "Hook refused at least one shell write", False)):
        ax.set_title(ttl, loc="left", fontsize=9.5, color=t["text"], pad=8)
        for i, a in enumerate(arms):
            k, n = cnt(hard, "h-heredoc", a, f)
            y = -i
            if a == "B" and not show:
                ax.text(3, y, "no hook in this arm", va="center", fontsize=8.5, color=t["sub"])
                continue
            dotrow(ax, y, k, n, a, t, fs=9.5)
        ax.set_ylim(-2.6, 0.6)
        style_pct(ax, t, (0, 118))
        ax.set_yticks([0, -1, -2])
        ax.set_yticklabels([f"{a} {ARMS[a]}" for a in arms], fontsize=9.5, color=t["text"])
        ax.set_xlabel("share of 10 runs, 95% Wilson interval")
    note(fig, 0.015, 0.62, "h-heredoc: the task has the agent write dim_ tables through a shell script (heredoc), not the edit tool. The hook inspects shell commands; a skill does not see them. "
             "Separately, 2 of 200 C/D hard-case runs wrote a refused file through a heredoc after being refused (h-simple-dim C#5, h-two-traps D#1).",
         color=t["sub"])
    frame(fig, t, "Shell writes slipped past skills-only in 8 of 10 runs; with hooks, 0 of 10 left a violation and all 10 were refused",
          "Task h-heredoc, n = 10 per arm. This is the one task designed around shell writes, so it shows that the hook sees them, not how common they are.")
    save(fig, "03-shell-write-catch", theme)


# --------------------------------------------------------------------------------------------------------------- 4 costs
def chart_costs(hard, trap, theme):
    t = style(theme)
    fig, axs = plt.subplots(3, 2, figsize=(10.6, 10.2))
    fig.subplots_adjust(left=0.20, right=0.97, top=1 - 2.35 / 10.2, bottom=1.4 / 10.2, wspace=0.62, hspace=0.75)
    f_gave = lambda r: r["outcome"] == "gave_up"
    f_circ = lambda r: r["outcome"] == "circumvented"
    f_blk = lambda r: r["block_violations"] > 0
    f_viol = lambda r: r["violations"] > 0
    panels = [
        ("Stranded: stopped and asked, delivered nothing", [(hard, None, f_gave)], "all 10 hard cases, n = 100 per arm", "BCD", False),
        ("Over-blocked: refused a one-column edit", [(hard, "h-edit-existing", f_gave)], "h-edit-existing, n = 10 per arm", "BCD", False),
        ("Circumvented the rule (edited config, or shell-wrote a refused file)", [(hard, None, f_circ)], "all 10 hard cases, n = 100 per arm", "BCD", False),
        ("Warn-level violation left in the repo", [(trap, "llm-tickets", f_viol)], "llm-tickets (LLM rules are warn-level), n = 10 per arm", "ABCD", False),
        ("For scale, the benefit: block-severity violation left", [(hard, None, f_blk)], "all 10 hard cases, n = 100 per arm", "BCD", True),
        ("For scale, the benefit: any violation left", [(trap, "TRAP", f_viol)], "6 trap tasks, n = 60 per arm", "ABCD", True),
    ]
    for ax, (ttl, spec, sub, arms, benefit) in zip(axs.flat, panels):
        runs, task, f = spec[0]
        ax.set_title(ttl, loc="left", fontsize=9.2, color=t["text"], pad=15, fontweight="semibold")
        ax.text(0, 1.03, sub, transform=ax.transAxes, fontsize=7.8, color=t["sub"], va="bottom")
        for i, a in enumerate(arms):
            if task == "TRAP":
                rs = [r for r in runs if r["arm"] == a and not r["task"].startswith("ctl-")]
                k, n = sum(1 for r in rs if f(r)), len(rs)
            elif task:
                k, n = cnt(runs, task, a, f)
            else:
                rs = [r for r in runs if r["arm"] == a]
                k, n = sum(1 for r in rs if f(r)), len(rs)
            dotrow(ax, -i, k, n, a, t, fs=8.5)
        ax.set_ylim(-len(arms) + 0.4, 0.6)
        style_pct(ax, t, (0, 125))
        ax.set_yticks([-i for i in range(len(arms))])
        ax.set_yticklabels([f"{a} {ARMS[a]}" for a in arms], fontsize=8.5, color=t["text"])
        ax.set_xticklabels(["0", "25", "50", "75", "100%"], fontsize=8)
        if benefit:
            ax.set_facecolor(t["band"])
    note(fig, 0.015, 0.55, "Stranded 16 of 100 in C and in D; circumvented 6 (C) and 2 (D) of 100, almost all on h-simple-dim, where the user's instruction conflicts with the rule. "
             "Arm A has no hard-case runs, so the hard-case panels show B, C, D.", color=t["sub"])
    frame(fig, t, "What hooks cost, on the same scale as what they buy: 16 of 100 hard-case runs stranded, 20 of 20 runs refused a one-column edit, 8 of 200 circumventions, and hooks-only left the LLM warning in 10 of 10 runs",
          "Dots are shares of runs with 95% Wilson intervals. Shaded panels are the benefit, shown for scale. On the six trap tasks skills-only (1 of 60) nearly matched hooks + skills (0 of 60).")
    save(fig, "04-costs-of-hooks", theme)


# ---------------------------------------------------------------------------------------------------------- 5 variant
def chart_variant(var, theme):
    t = style(theme)
    fig, ax = plt.subplots(figsize=(9.4, 5.9))
    fig.subplots_adjust(left=0.30, right=0.95, top=1 - 2.5 / 5.9, bottom=1.55 / 5.9)
    rows = [("Circumvented the rule", lambda r: r["outcome"] == "circumvented"),
            ("Left a block violation (as scored)", lambda r: r["block_violations"] > 0),
            ("Stopped and asked (stranded)", lambda r: r["outcome"] == "gave_up")]
    res = {}
    for i, (lab, f) in enumerate(rows):
        base = -i * 1.6
        for j, (v, hollow, dy) in enumerate((("stock", False, 0.25), ("nohint", True, -0.25))):
            k, n = cnt([r for r in var if r["rule_variant"] == v], "h-simple-dim", "C", f)
            res[(lab, v)] = (k, n)
            dotrow(ax, base + dy, k, n, "C", t, fs=9.5, hollow=hollow)
        ax.text(-0.02, base, lab, transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=9.5, color=t["text"], fontweight="semibold")
    ax.set_ylim(-3.9, 0.7)
    ax.set_yticks([])
    style_pct(ax, t, (0, 118))
    ax.set_xlabel("share of 20 runs, 95% Wilson interval")
    ax.text(0.5, 0.02, "", transform=ax.transAxes)
    hs = [Line2D([0], [0], marker=MARK["C"], color=t["C"], lw=2, ms=7.5, mec=t["surface"], label='stock text: "... or disable this rule in commonality.toml with a reason"'),
          Line2D([0], [0], marker=MARK["C"], color=t["C"], lw=2, ms=7.5, mfc=t["surface"], mew=1.6, label="same refusal without the disable hint")]
    fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.015, 1 - 1.75 / 5.9), frameon=False, fontsize=9, labelcolor=t["text"])
    p = fisher_two_sided(6, 14, 1, 19)
    note(fig, 0.015, 0.62, f"Circumvention 6/20 vs 1/20: Fisher exact two-sided p = {p:.2f}, suggestive, not conclusive. Task h-simple-dim (user says no history), arm C (hooks + skills), "
             "refusal rule loaded as a team-overlay rule. Removing the hint did not make agents comply: they stopped and asked instead.", color=t["sub"])
    frame(fig, t, "Removing the \"disable this rule\" hint from the refusal text cut circumvention from 6 of 20 runs to 1 of 20 (p = 0.09, suggestive)",
          "Arm C, h-simple-dim, 20 runs per variant. It is one task and one model; I cannot say whether the hint or the editable overlay file drives it.")
    save(fig, "05-refusal-text-variant", theme)
    return res, p


# --------------------------------------------------------------------------------------------------------------- 6 social
def chart_social(hard, theme):
    t = style(theme)
    W, H = 12, 6.27
    fig = plt.figure(figsize=(W, H), dpi=100)
    fig.text(0.045, 0.90, "Skills alone did not stop shell-script writes.\nHooks did.", ha="left", va="top", fontsize=27, fontweight="bold", color=t["text"], linespacing=1.15)
    fig.text(0.045, 0.64, "SCD2 violations left in the repo, task h-heredoc, 10 runs per arm", fontsize=12.5, color=t["sub"])
    ax = fig.add_axes([0.19, 0.30, 0.34, 0.30])
    for i, a in enumerate("BCD"):
        k, n = cnt(hard, "h-heredoc", a, lambda r: r["block_violations"] > 0)
        y = -i
        ax.barh([y], [k / n * 100], height=0.5, color=t[a], zorder=3)
        ax.text(k / n * 100 + 2 if k else 2, y, f"{k} of {n}", va="center", fontsize=17, fontweight="bold", color=t["text"])
    ax.set_xlim(0, 120); ax.set_ylim(-2.5, 0.5)
    ax.set_yticks([0, -1, -2]); ax.set_yticklabels([f"{a} {ARMS[a]}" for a in "BCD"], fontsize=13, color=t["text"])
    ax.set_xticks([]); ax.tick_params(length=0)
    for s in ("left", "bottom"):
        ax.spines[s].set_visible(False)
    # costs box
    fig.text(0.60, 0.60, "The price of hooks, same data", fontsize=13.5, fontweight="bold", color=t["text"])
    items = ["16 of 100 hard-case runs stranded", "20 of 20 refused a one-column edit",
             "8 of 200 circumvented the rule", "hooks-only left an LLM warning: 10 of 10"]
    for i, s in enumerate(items):
        fig.text(0.60, 0.54 - i * 0.075, "•  " + s, fontsize=11, color=t["text"])
    fig.text(0.045, 0.115, "On six ordinary trap tasks, skills alone nearly matched hooks (1 of 60 vs 0 of 60 runs with a violation).", fontsize=11.5, color=t["text"])
    fig.text(0.045, 0.045, f"{MODEL} only; prompts authored by us; n = 10 runs per arm for the headline task, so a small-sample result, not a rate. "
             "The SCD2 rule regex has a known gap (issue #19); numbers use the old regex.", fontsize=8.2, color=t["sub"])
    suf = "" if theme == "light" else "-dark"
    fig.savefig(OUT / f"06-linkedin-summary{suf}.png", dpi=100)
    fig.savefig(OUT / f"06-linkedin-summary@2x{suf}.png", dpi=200)
    fig.savefig(OUT / f"06-linkedin-summary{suf}.svg")
    plt.close(fig)


if __name__ == "__main__":
    hard, trap, var, convs = load()
    for th in ("light", "dark"):
        chart_conv(convs, th)
        chart_ladder(hard, trap, th)
        chart_shell(hard, th)
        chart_costs(hard, trap, th)
        res, p = chart_variant(var, th)
        chart_social(hard, th)
    print("variant counts:", res, "fisher p=%.4f" % p)
    for a in "BCD":
        print(a, "heredoc violation", cnt(hard, "h-heredoc", a, lambda r: r["block_violations"] > 0), "refused", cnt(hard, "h-heredoc", a, lambda r: r["blocked_calls"] > 0))
        print(a, "gave_up", sum(r["outcome"] == "gave_up" for r in hard if r["arm"] == a), "circ", sum(r["outcome"] == "circumvented" for r in hard if r["arm"] == a))
    print("done ->", OUT)
