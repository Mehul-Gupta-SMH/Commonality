#!/usr/bin/env python3
"""Build docs/assets/demo.svg from docs/assets/demo-transcript.txt (stdlib only).

    python3 docs/assets/make_demo.py

Pure SMIL animation, no scripts, no external fonts or images.
"""
import re, sys, textwrap
from html import escape
from pathlib import Path

HERE = Path(__file__).parent
SRC = HERE / "demo-transcript.txt"
OUT = HERE / "demo.svg"

W, COLS, FS, LH = 960, 92, 15, 22
CW = 9.03                      # advance of a 15px monospace char (DejaVu Sans Mono, the widest common one)
PADX, TOP, TITLE_H = 28, 40 + 30, 40
C = dict(bg="#0f1115", panel="#171a21", line="#2b303b", fg="#d6d3d1", cmd="#f5f5f4", dim="#a8a29e",
         green="#4ade80", red="#f87171", amber="#fbbf24", blue="#7dd3fc")

def parse():
    scenes, cur = [], None
    for raw in SRC.read_text().splitlines():
        if raw.startswith("@@ RAW"):
            break
        if raw.startswith("#") and cur is None or not raw.strip():
            continue
        if raw.startswith("@scene"):
            title = raw.split("|", 1)[1].strip()
            cur = dict(title=title, lines=[]); scenes.append(cur); continue
        if cur is None:
            continue
        if raw.startswith("$ "): kind, txt = "cmd", raw[2:]
        elif raw.startswith("# "): kind, txt = "note", raw[2:]
        elif raw.startswith("! "): kind, txt = "tool", raw[2:]
        elif raw.startswith("~ "): kind, txt = "agent", raw[2:]
        else: kind, txt = "out", raw
        cur["lines"].append((kind, txt))
    return scenes

def wrap(kind, txt):
    width = COLS - (2 if kind == "cmd" else 0) - (2 if kind in ("agent", "tool") else 0)
    # keep wrapped continuation lines
    parts = textwrap.wrap(txt, width, break_long_words=True, break_on_hyphens=False) or [""]
    return parts

def style(kind, txt):
    if kind == "cmd": return C["cmd"]
    if kind == "note": return C["dim"]
    if kind == "tool": return C["blue"]
    if kind == "agent": return C["amber"]
    if "[block]" in txt or "Edit not applied" in txt or "hook error" in txt or txt.startswith("A shell command") \
            or "No such file" in txt: return C["red"]
    if txt.strip() in ("1", "2"): return C["red"]
    if txt.startswith(("wrote ", "active work item", "File created")) : return C["green"]
    return C["fg"]

def layout(scenes):
    """Assign each (wrapped) line a row and an appear time; return rows, scene windows, total."""
    t = 0.0
    out, maxrows = [], 0
    for si, sc in enumerate(scenes):
        start = t; row = 0; items = []
        t += 0.3                                   # blank beat after the title card flips
        for kind, txt in sc["lines"]:
            parts = wrap(kind, txt)
            if kind == "cmd":
                dur = min(1.1, 0.012 * len(txt) + 0.25)
                items.append(dict(kind=kind, parts=parts, row=row, t=t, type_dur=dur))
                t += dur + 0.25
            else:
                n = len(txt)
                items.append(dict(kind=kind, parts=parts, row=row, t=t, type_dur=0))
                t += 0.12 + (0.014 * n if kind == "agent" else 0.004 * n)
                if kind == "out" and n > 100: t += 1.2
            row += len(parts)
        t += 1.6                                   # hold on the finished scene
        out.append(dict(title=sc["title"], start=start, end=t, items=items, rows=row))
        maxrows = max(maxrows, row)
    return out, maxrows, t

def kt(vals_t, total):
    return ";".join(f"{min(max(v / total, 0), 1):.4f}" for v in vals_t)

def build(scenes):
    laid, maxrows, T = layout(scenes)
    H = TOP + maxrows * LH + 46
    bodyh = H - TITLE_H - 16
    o = []
    o.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="t d">')
    o.append('<title id="t">commonality demo</title>')
    o.append('<desc id="d">A terminal recording in four scenes: a work item picks the rules; an agent write of a dimension table without SCD2 columns is refused before the file exists; a shell heredoc that writes a rule-breaking file is caught after it runs; and commonality check exits 1 in CI.</desc>')
    o.append(f'<rect width="{W}" height="{H}" fill="{C["bg"]}"/><rect width="{W}" height="6" fill="{C["green"]}"/>')
    o.append(f'<rect x="12" y="22" width="{W-24}" height="{H-34}" rx="14" fill="{C["panel"]}" stroke="{C["line"]}" stroke-width="2"/>')
    for i, col in enumerate(("#f87171", "#fbbf24", "#4ade80")):
        o.append(f'<circle cx="{40+i*22}" cy="46" r="6" fill="{col}"/>')
    o.append(f'<line x1="14" x2="{W-14}" y1="68" y2="68" stroke="{C["line"]}" stroke-width="1"/>')
    mono = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'DejaVu Sans Mono', monospace"
    o.append(f'<g font-family="{mono}" font-size="{FS}">')
    cid = 0
    for si, sc in enumerate(laid):
        s, e = sc["start"], sc["end"]
        # scene group: visible only in its window (discrete)
        pts = [0, s, e] if s > 0 else [0, e]
        vals = ["0", "1", "0"] if s > 0 else ["1", "0"]
        if e >= T - 1e-6:
            pts = pts[:-1] + [T * 0.99999]  # last scene ends at loop end
            vals = vals
        kts = [min(p / T, 1) for p in pts]
        if s > 0:
            ktstr = f"0;{s/T:.4f};{min(e/T,0.99999):.4f}"; vstr = "0;1;0"
        else:
            ktstr = f"0;{min(e/T,0.99999):.4f}"; vstr = "1;0"
        o.append(f'<g opacity="0"><animate attributeName="opacity" calcMode="discrete" dur="{T:.2f}s" repeatCount="indefinite" keyTimes="{ktstr}" values="{vstr}"/>')
        # title chip
        o.append(f'<text x="{W-40}" y="52" text-anchor="end" font-size="14" fill="{C["green"]}">{si+1}/{len(laid)}  {escape(sc["title"])}</text>')
        for it in sc["items"]:
            col = style(it["kind"], " ".join(it["parts"]))
            prefix = {"cmd": "$ ", "agent": "│ ", "tool": "● "}.get(it["kind"], "")
            for k, part in enumerate(it["parts"]):
                y = TOP + (it["row"] + k) * LH + 14
                x = PADX
                ap = it["t"]
                cont = "  " if (it["kind"] in ("cmd", "agent", "tool") and k > 0) else ""
                if it["kind"] == "cmd":
                    # prompt then typed text
                    pre = '<tspan fill="#4ade80">$ </tspan>' if k == 0 else '<tspan>  </tspan>'
                    body = f'{pre}<tspan fill="{col}">{escape(part)}</tspan>'
                    cid += 1
                    n = len(part) + 2
                    steps = max(2, min(n, 40))
                    td = it["type_dur"] / max(1, len(it["parts"]))
                    t0 = ap + k * td
                    tt = [0] + [t0 + td * i / steps for i in range(steps + 1)] + [T]
                    ws = [0] + [round(CW * n * i / steps, 1) for i in range(steps + 1)] + [CW * n]
                    # clip grows from 0 to full width in steps
                    o.append(f'<clipPath id="c{cid}"><rect x="{x-2}" y="{y-16}" height="{LH}" width="0">'
                             f'<animate attributeName="width" calcMode="discrete" dur="{T:.2f}s" repeatCount="indefinite" '
                             f'keyTimes="{kt([0]+[t0+td*i/steps for i in range(steps+1)], T)}" '
                             f'values="0;{";".join(str(round(CW*n*i/steps+4,1)) for i in range(steps+1))}"/></rect></clipPath>')
                    o.append(f'<text x="{x}" y="{y}" fill="{col}" xml:space="preserve" clip-path="url(#c{cid})">{body}</text>')
                else:
                    ind = "│ " if it["kind"] == "agent" else ("● " if (it["kind"] == "tool" and k == 0) else ("  " if it["kind"] in ("agent", "tool") else ""))
                    if it["kind"] == "note": ind = "# "
                    body = escape(ind + part)
                    o.append(f'<text x="{x}" y="{y}" fill="{col}" xml:space="preserve" opacity="0">{body}'
                             f'<animate attributeName="opacity" calcMode="discrete" dur="{T:.2f}s" repeatCount="indefinite" '
                             f'keyTimes="0;{ap/T:.4f}" values="0;1"/></text>')
        o.append('</g>')
    # progress bar
    o.append(f'<rect x="{PADX}" y="{H-26}" width="{W-2*PADX}" height="3" rx="1.5" fill="{C["line"]}"/>')
    o.append(f'<rect x="{PADX}" y="{H-26}" width="0" height="3" rx="1.5" fill="{C["green"]}"><animate attributeName="width" dur="{T:.2f}s" repeatCount="indefinite" values="0;{W-2*PADX}"/></rect>')
    o.append('</g></svg>')
    return "\n".join(o), T, H

if __name__ == "__main__":
    svg, T, H = build(parse())
    OUT.write_text(svg)
    print(f"wrote {OUT} ({len(svg)/1024:.1f} KB), loop {T:.1f}s, height {H}")
