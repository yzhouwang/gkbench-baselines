"""The frontier chart (FRONTIER.md section 1): every arm played in games, at its measured CPU (same-machine timing
sample, x the tuned setting) and its score against the tuned setting on the same C1 deals, with 95 % intervals on
both. Reads the reader's output files (out/frontier/pilot-read-*.json): for each arm the read with the most deals
(a final read over an interim one); the control's point is the reversed "tuned vs control" contrast of the same read.
Writes one HTML file (inline SVG, hover titles, a table view, light and dark modes).

With --c2, a second panel below on the same scales: the arms' C2 reads (out/frontier/c2-read-*.json, addendum 8),
each arm's deal-equal point against the tuned setting with the interval that resamples questions then deals, at the
arm's C1 CPU (the timing samples are C1's); the control's point is the reversed "tuned vs control" contrast.

    frontier_chart.py OUT.html READ.json [READ.json ...] [--c2 C2READ.json ...]
"""
from __future__ import annotations

import html
import json
import sys

TUNED, CONTROL = "low-seq-z2+ord-32", "control"
# arm: (short label, family, label offset dx, dy, anchor, without the reconciling step)
ARMS = {
    "race3-16x2": ("A: race, 3 moves, 16+16 worlds", "race", 10, -10, "start", False),
    "race3-8x3": ("B: race, 3 moves, 8+8+8 worlds", "race", 10, 18, "start", False),
    "reuse-race3-16x2": ("R2: A with reuse", "race", -10, -10, "end", False),
    "reuse-race3-8x3": ("S1: B with reuse", "race", -10, 18, "end", False),
    "reuse-race3q-8x3": ("S2: S1, two moves after a look", "race", 10, 18, "start", False),
    "norecon-race3-16x2": ("N3: A without reconciling", "race", 10, -8, "start", True),
    "norecon-race3-8x3": ("N4: B without reconciling", "race", 10, 18, "start", True),
    "norecon-race3-32x2": ("N5: A on 32+32 worlds, without reconciling", "race", 10, -10, "start", True),
    "reuse-tuned": ("R1: tuned with reuse", "step", 10, 18, "start", False),
    "reusesel-tuned": ("R3: tuned with selective reuse", "step", 10, 18, "start", False),
    "norecon-tuned": ("N1: tuned without reconciling", "step", 10, 18, "start", True),
    "turnrecon-tuned": ("N2: tuned, reconciling in the turn", "step", 10, -10, "start", False),
}
FAMILY = {"ref": ("the frozen player and the tuned setting (the chord between them)", "--series-1"),
          "race": ("a race over the proposer's first three moves (A, B and what was built on them)", "--series-2"),
          "step": ("the tuned setting's two moves, with a cheaper search step", "--series-3")}


def inv(c):
    """'tuned vs control' (percent, ratio scale) reversed to 'control vs tuned'."""
    f = lambda p: (1 / (1 + p / 100) - 1) * 100            # noqa: E731
    return f(c["point_x"]), f(c["hi_x"]), f(c["lo_x"])


def collect(paths):
    best = {}
    for p in paths:
        d = json.loads(open(p).read())
        for arm in d["arms"]:
            k = f"{arm} vs {TUNED}"
            if k not in d["contrasts"]:
                continue
            panel = next(v for v in d["timing"].values() if arm in v)
            if arm not in best or d["deals"] > best[arm]["deals"]:
                c = d["contrasts"][k]
                best[arm] = dict(deals=d["deals"], kind=d["kind"], y=c["point_x"], ylo=c["lo_x"], yhi=c["hi_x"],
                                 x=panel[arm]["cpu_x"], xlo=panel[arm]["lo"], xhi=panel[arm]["hi"])
        k = f"{TUNED} vs {CONTROL}"
        if k in d["contrasts"] and (CONTROL not in best or d["deals"] > best[CONTROL]["deals"]):
            t = next(v for v in d["timing"].values() if CONTROL in v) if any(CONTROL in v for v in d["timing"].values()) else None
            y, ylo, yhi = inv(d["contrasts"][k])
            best[CONTROL] = dict(deals=d["deals"], kind=d["kind"], y=y, ylo=ylo, yhi=yhi,
                                 x=t[CONTROL]["cpu_x"] if t else 0.4773, xlo=t[CONTROL]["lo"] if t else 0.4604,
                                 xhi=t[CONTROL]["hi"] if t else 0.4933)
    return best


def collect_c2(paths, c1):
    """Each arm's C2 verdict read (the read that gave it its verdict), at its C1 CPU."""
    best = {}
    for p in paths:
        d = json.loads(open(p).read())
        for arm in d["verdicts"]:
            c = d["contrasts"][f"{arm} vs {TUNED}"]
            pt, q = c["deal_equal"], c["deal_equal_by_question"]
            best[arm] = dict(deals=d["deals"], kind=f"C2 {d['kind']}", y=pt["point_x"], ylo=q["lo_x"], yhi=q["hi_x"],
                             x=c1[arm]["x"], xlo=c1[arm]["xlo"], xhi=c1[arm]["xhi"])
        k = f"{TUNED} vs {CONTROL}"
        if k in d["contrasts"] and CONTROL not in best:
            c = d["contrasts"][k]
            y, ylo, yhi = inv(dict(point_x=c["deal_equal"]["point_x"], lo_x=c["deal_equal_by_question"]["lo_x"],
                                   hi_x=c["deal_equal_by_question"]["hi_x"]))
            best[CONTROL] = dict(deals=d["deals"], kind="C2 stored", y=y, ylo=ylo, yhi=yhi, x=c1[CONTROL]["x"],
                                 xlo=c1[CONTROL]["xlo"], xhi=c1[CONTROL]["xhi"])
    return best


def mark(x, y, col, diamond, hollow):
    """The point's mark: a circle, or a diamond for an arm without the reconciling step; hollow for an interim read."""
    fill, stroke = ("var(--surface-1)", col) if hollow else (col, "var(--surface-1)")
    if diamond:
        return (f'<path class="dot" fill="{fill}" stroke="{stroke}" d="M{x:.1f} {y - 7.5:.1f} L{x + 7.5:.1f} {y:.1f} '
                f'L{x:.1f} {y + 7.5:.1f} L{x - 7.5:.1f} {y:.1f} Z"/>')
    return f'<circle class="dot" fill="{fill}" stroke="{stroke}" cx="{x:.1f}" cy="{y:.1f}" r="6"/>'


def panel(pts, x0, x1, y0, y1, W, H, L, R, T, B, set_name):
    """One panel's SVG elements and its table rows."""
    X = lambda v: L + (v - x0) / (x1 - x0) * (W - L - R)          # noqa: E731
    Y = lambda v: T + (y1 - v) / (y1 - y0) * (H - T - B)          # noqa: E731
    s = []
    for g in [round(x0 + 0.1 * i, 1) for i in range(0, 12)]:
        if g <= x1:
            s.append(f'<line class="grid" x1="{X(g):.1f}" x2="{X(g):.1f}" y1="{T}" y2="{H - B}"/>'
                     f'<text class="tick" x="{X(g):.1f}" y="{H - B + 18}" text-anchor="middle">{g:.1f}</text>')
    for g in range(int(y0) - int(y0) % 2, int(y1) + 1, 2):
        if y0 <= g <= y1:
            s.append(f'<line class="{"axis" if g == 0 else "grid"}" x1="{L}" x2="{W - R}" y1="{Y(g):.1f}" y2="{Y(g):.1f}"/>'
                     f'<text class="tick" x="{L - 8}" y="{Y(g) + 4:.1f}" text-anchor="end">{g:+d} %</text>')
    s.append(f'<text class="axlabel" x="{(L + W - R) / 2}" y="{H - 14}" text-anchor="middle">CPU, x the tuned setting '
             f'(same-machine timing samples, C1)</text>')
    s.append(f'<text class="axlabel" transform="rotate(-90)" x="{-(T + H - B) / 2}" y="18" text-anchor="middle">'
             f'score against the tuned setting, same deals</text>')
    s.append(f'<text class="ptitle" x="{L}" y="{T - 10}">{html.escape(set_name)}</text>')
    c = pts[CONTROL]
    s.append(f'<line class="chord" x1="{X(c["x"]):.1f}" y1="{Y(c["y"]):.1f}" x2="{X(1):.1f}" y2="{Y(0):.1f}"/>')
    rows = []
    order = [CONTROL, TUNED] + [a for a in ARMS if a in pts]
    for a in order:
        v = pts[a]
        lab, fam, dx, dy, anc, norec = (("the frozen player (control)", "ref", 10, 18, "start", False) if a == CONTROL else
                                        ("the tuned setting", "ref", -10, 18, "end", False) if a == TUNED else ARMS[a])
        col = f"var({FAMILY[fam][1]})"
        interval = "questions then deals" if v["kind"].startswith("C2") else "families then deals"
        tip = (f"{set_name}. {lab} ({a}): {v['y']:+.2f} % [{v['ylo']:+.2f}, {v['yhi']:+.2f}] against the tuned setting on "
               f"{v['deals']:,} deals ({v['kind']} read; {interval} resampled); CPU {v['x']:.2f} x [{v['xlo']:.2f}, {v['xhi']:.2f}]")
        g = [f'<g class="pt" tabindex="0"><title>{html.escape(tip)}</title>']
        if v["yhi"] > v["ylo"]:
            g.append(f'<line class="ci" stroke="{col}" x1="{X(v["x"]):.1f}" x2="{X(v["x"]):.1f}" y1="{Y(v["ylo"]):.1f}" y2="{Y(v["yhi"]):.1f}"/>')
        if v["xhi"] > v["xlo"]:
            g.append(f'<line class="ci" stroke="{col}" x1="{X(v["xlo"]):.1f}" x2="{X(v["xhi"]):.1f}" y1="{Y(v["y"]):.1f}" y2="{Y(v["y"]):.1f}"/>')
        g.append(f'<circle class="hit" cx="{X(v["x"]):.1f}" cy="{Y(v["y"]):.1f}" r="14"/>'
                 + mark(X(v["x"]), Y(v["y"]), col, norec, v["kind"] == "interim") +
                 f'<text class="lab" x="{X(v["x"]) + dx:.1f}" y="{Y(v["y"]) + dy:.1f}" text-anchor="{anc}">{html.escape(lab.split(":")[0])}</text></g>')
        s.append("".join(g))
        rows.append(f"<tr><td>{html.escape(set_name.split(':')[0])}</td><td>{html.escape(lab)}</td><td><code>{a}</code></td>"
                    f"<td>{v['x']:.2f} [{v['xlo']:.2f}, {v['xhi']:.2f}]</td>"
                    f"<td>{v['y']:+.2f} % [{v['ylo']:+.2f}, {v['yhi']:+.2f}]</td><td>{v['deals']:,} ({v['kind']})</td></tr>")
    return "".join(s), rows


def main():
    argv = sys.argv[1:]
    c2_paths = []
    if "--c2" in argv:
        i = argv.index("--c2")
        c2_paths, argv = argv[i + 1:], argv[:i]
    out, paths = argv[0], argv[1:]
    pts = collect(paths)
    pts[TUNED] = dict(deals=pts[CONTROL]["deals"], kind="reference", y=0.0, ylo=0.0, yhi=0.0, x=1.0, xlo=1.0, xhi=1.0)
    panels = [(pts, "C1: 4,185 new deals of the tuning set's questions (five collections)")]
    if c2_paths:
        p2 = collect_c2(c2_paths, pts)
        p2[TUNED] = dict(deals=p2[CONTROL]["deals"], kind="reference", y=0.0, ylo=0.0, yhi=0.0, x=1.0, xlo=1.0, xhi=1.0)
        panels.append((p2, "C2: 774 deals of the HIF core's held-out families (no question or family of C1)"))
    W, H, L, R, T, B = 920, 520, 70, 150, 40, 60
    allp = [v for q, _n in panels for v in q.values()]
    xs = [v[k] for v in allp for k in ("xlo", "xhi")]
    ys = [v[k] for v in allp for k in ("ylo", "yhi")]
    x0, x1 = min(0.4, int((min(xs) - 0.02) * 10) / 10), max(1.1, max(xs) + 0.02)
    y0, y1 = min(-4.0, min(ys) - 0.5), max(8.0, max(ys) + 0.5)
    svgs, rows = [], []
    for q, name in panels:
        body, r = panel(q, x0, x1, y0, y1, W, H, L, R, T, B, name)
        svgs.append(f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="{html.escape(name)}: score against CPU for each played arm">{body}</svg>')
        rows += r
    pts = {k: v for q, _n in panels for k, v in q.items()}
    leg = "".join(f'<li><svg width="16" height="16">{mark(8, 8, f"var({c2})", False, False)}</svg>{html.escape(t2)}</li>'
                  for t2, c2 in FAMILY.values())
    leg += (f'<li><svg width="16" height="16">{mark(8, 8, "var(--text-secondary)", True, False)}</svg>diamond: without the '
            f'reconciling step</li><li><svg width="16" height="16">{mark(8, 8, "var(--text-secondary)", False, True)}</svg>'
            f'hollow: interim read (half the deals); filled: final read</li>')
    kinds = "; ".join(name.split(":")[0] + ": " + " and ".join(sorted({v["kind"].replace("C2 ", "") for k, v in q.items()
                                                                       if k not in (TUNED, CONTROL)})) + " reads"
                      for q, name in panels)
    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>FanBudget: score against CPU, measured in games</title>
<style>
.viz-root {{ color-scheme: light; --surface-1: #ffffff; --text-primary: #191919; --text-secondary: #666666;
  --grid: #e6e6e6; --axis: #b3b3b3; --series-1: #257de0; --series-2: #f47230; --series-3: #00b894;
  background: var(--surface-1); color: var(--text-primary); font: 14px/1.45 -apple-system, "Segoe UI", sans-serif;
  max-width: 940px; margin: 0 auto; padding: 16px; }}
@media (prefers-color-scheme: dark) {{ :root:where(:not([data-theme="light"])) .viz-root {{ color-scheme: dark;
  --surface-1: #191919; --text-primary: #efefef; --text-secondary: #9c9c9c; --grid: #2e2e2e; --axis: #555555;
  --series-1: #338ced; --series-2: #e76624; --series-3: #00a888; }} }}
:root[data-theme="dark"] .viz-root {{ color-scheme: dark; --surface-1: #191919; --text-primary: #efefef;
  --text-secondary: #9c9c9c; --grid: #2e2e2e; --axis: #555555; --series-1: #338ced; --series-2: #e76624; --series-3: #00a888; }}
body {{ margin: 0; background: var(--surface-1, #fff); }}
h1 {{ font-size: 18px; margin: 0 0 4px; }} p.sub {{ color: var(--text-secondary); margin: 0 0 10px; }}
ul.legend {{ list-style: none; padding: 0; margin: 0 0 8px; display: flex; flex-wrap: wrap; gap: 6px 18px; color: var(--text-secondary); }}
ul.legend li {{ display: flex; align-items: center; gap: 6px; }}
svg.chart {{ width: 100%; height: auto; display: block; }}
.grid {{ stroke: var(--grid); stroke-width: 1; }} .axis {{ stroke: var(--axis); stroke-width: 1; }}
.tick {{ fill: var(--text-secondary); font-size: 12px; font-variant-numeric: tabular-nums; }}
.axlabel {{ fill: var(--text-secondary); font-size: 12px; }}
.chord {{ stroke: var(--series-1); stroke-width: 2; stroke-linecap: round; opacity: .55; }}
.ci {{ stroke-width: 2; stroke-linecap: round; opacity: .45; }}
.dot {{ stroke-width: 2.5; }} .hit {{ fill: transparent; }}
.lab {{ fill: var(--text-primary); font-size: 12px; }}
.ptitle {{ fill: var(--text-primary); font-size: 13px; font-weight: 600; }}
.pt:hover .ci, .pt:focus .ci {{ opacity: 1; }} .pt:focus {{ outline: none; }}
.pt:hover .lab, .pt:focus .lab {{ font-weight: 600; }}
table {{ border-collapse: collapse; width: 100%; margin-top: 12px; font-size: 13px; }}
td, th {{ text-align: left; padding: 4px 8px; border-bottom: 1px solid var(--grid); }}
td:nth-child(4), td:nth-child(5) {{ font-variant-numeric: tabular-nums; }}
details summary {{ cursor: pointer; color: var(--text-secondary); margin-top: 8px; }}
</style></head><body><div class="viz-root">
<h1>FanBudget after the tuning: score against CPU, measured in games</h1>
<p class="sub">Every point is a played arm ({kinds}), against the tuned setting's stored games on the same
deals. Scores are means of the log score ratio a deal, shown as percent: on C1 families weigh equally within each
collection and the five collections equally, the 95 % bars resampling families then deals; on C2 every deal weighs
equally, the bars resampling questions then deals. CPU from C1's same-machine timing samples, deals resampled. The line is the chord from the frozen player to the tuned setting: a point above it buys
more score for its CPU than mixing the two would. Both panels share their scales. Hover a point for its numbers.</p>
<ul class="legend">{leg}</ul>
{"".join(svgs)}
<details open><summary>Table view</summary><table><thead><tr><th>set</th><th>arm</th><th>setting</th><th>CPU x tuned [95 %]</th>
<th>against the tuned setting [95 %]</th><th>deals (read)</th></tr></thead><tbody>{"".join(rows)}</tbody></table></details>
</div></body></html>
"""
    open(out, "w").write(doc)
    print(f"{out}: {sum(len(q) for q, _n in panels)} points in {len(panels)} panel(s)")


if __name__ == "__main__":
    sys.exit(main())
