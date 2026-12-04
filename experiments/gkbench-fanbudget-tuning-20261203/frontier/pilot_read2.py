"""pilot_read2.py: the registered reads of the pilot's arms (PILOT.md, addenda 1 to 4).

    pilot_read2.py BOUND --arms A,B,... [--stop REASON] [--reps N] [--tag NAME]

BOUND is 418 (the one interim look of the named arms) or 837 (their final read). Any other bound is a resource stop:
it needs --stop with the reason, must be the largest prefix every named arm is complete to, and the read is labelled
as stopped. --arms is required; every named arm must be complete to the bound, or the reader prints nothing but each
arm's complete prefix and exits (it never drops an arm). Every read is appended to frontier/results/reads.log.

Arms: race3-16x2, race3-8x3 (out/pilot-race/**), reuse-tuned, reuse-race3-16x2 (out/pilot-reuse/**), reusesel-tuned
(out/pilot-sel/**), and stage 2's stacked arms of addendum 4 (out/pilot-stack/**: reuse-race3-8x3 and
reuse-race3q-8x3, or their reusesel- forms), against the stored confirmation rows of the tuned setting and the control (out/confirm/**) on C1
deals with rr below the bound. The statistic is fbtune/stats.py's, as registered. The selective arm is also given
for rr >= 20 alone (its rule was read off the deals with rr < 20).

Cost (addendum 3): CPU is the ratio of total CPU to the tuned setting's in the same-machine timing sample of the
arm's panel, which must be complete; a bound is met at the point, and the reader says where the interval's upper end
is above the bound. Kernel searches and world-actions are exact and come from the read's own rows.

Rewritten after the first pre-read review (reviews/frontier-review-pass1-astra.md) and before any pilot score was
read. Writes out/frontier/pilot-read-<bound>-<arms>[-tag].json."""
import glob
import json
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from fbtune import rows as R            # noqa: E402
from fbtune import stats as S           # noqa: E402

C1 = REPO / "units/confirm.json"
OUT_DIR, LOG = REPO / "out/frontier", REPO / "frontier/results/reads.log"
TUNED, CONTROL = "low-seq-z2+ord-32", "control"
A, B, R1, R2, R3 = "race3-16x2", "race3-8x3", "reuse-tuned", "reuse-race3-16x2", "reusesel-tuned"
STAGE = {A: "pilot-race", B: "pilot-race", R1: "pilot-reuse", R2: "pilot-reuse", R3: "pilot-sel"}
# stage 2 (addendum 4): the stacked arms, with the plain or the selective reuse rule
S1, S2, S1S, S2S = "reuse-race3-8x3", "reuse-race3q-8x3", "reusesel-race3-8x3", "reusesel-race3q-8x3"
STACK = {S1: ("P-S1", 0.56, -1.0, 1.5), S2: ("P-S2", 0.46, -1.5, 1.0),         # name, CPU bound, point against the
         S1S: ("P-S1", 0.61, -1.0, 1.5), S2S: ("P-S2", 0.51, -1.5, 1.0)}       # tuned setting, point against the control
STAGE.update({a: "pilot-stack" for a in STACK})
# addendum 5: the reconciling step dropped, or kept inside the turn only
N1, N2 = "norecon-tuned", "turnrecon-tuned"
NOREC = {N1: ("P-N1", 0.60, -1.5), N2: ("P-N2", 0.92, -0.5)}                    # name, CPU bound, point against tuned
STAGE.update({N1: "pilot-nr", N2: "pilot-nr"})
# addendum 6: the races of arms A and B on first searches alone (no reconciling step)
N3, N4 = "norecon-race3-16x2", "norecon-race3-8x3"
NOREC2 = {N3: ("P-N3", 0.55, 1.0, None), N4: ("P-N4", 0.38, -1.0, 0.0)}        # name, CPU bound, point against the
STAGE.update({N3: "pilot-nr3", N4: "pilot-nr3"})                                # tuned setting, against the control
# addendum 7 (conditional on N3's interim read): arm A's race on twice the worlds, without the step
N5 = "norecon-race3-32x2"
NOREC3 = {N5: ("P-N5", 1.0, 4.0, 0.0)}                  # name, CPU bound, point against tuned, point against arm A
STAGE.update({N5: "pilot-nr5"})
CONTROL_CPU_X, CONTROL_VS_TUNED = 0.477, -2.44                                   # the chord's low end (addendum 5)
INTERIM, FULL = 418, 837
SEL_FROM = 20
# the timing sample of each arm: file, its settings, its deals (C1 rr below)
PANELS = {"timing": ("out/pilot/timing.jsonl.gz", (CONTROL, TUNED, A, B), 20),
          "timing2": ("out/pilot/timing2.jsonl.gz", (TUNED, R1, R3, R2), 12)}
PANELS.update({"timing3": ("out/pilot/timing3.jsonl.gz", (TUNED, N1, N2), 12),
               "timing4": ("out/pilot/timing4.jsonl.gz", (TUNED, S1, S2), 12),
               "timing4s": ("out/pilot/timing4s.jsonl.gz", (TUNED, S1S, S2S), 12),
               "timing5": ("out/pilot/timing5.jsonl.gz", (TUNED, N3, N4), 12),
               "timing6": ("out/pilot/timing6.jsonl.gz", (TUNED, N5), 12)})
PANEL = {A: "timing", B: "timing", R1: "timing2", R2: "timing2", R3: "timing2", S1: "timing4", S2: "timing4",
         S1S: "timing4s", S2S: "timing4s", N1: "timing3", N2: "timing3", N3: "timing5", N4: "timing5", N5: "timing6"}
CPU_BOUND = {A: 1.1, B: 0.75, R1: 0.65, R2: 0.75}           # x the tuned setting's CPU (P-A, P-B, P-R1, P-R2)
CPU_BOUND.update({a: v[1] for a, v in STACK.items()})       # P-S1, P-S2 (addendum 4)
CPU_BOUND.update({a: v[1] for a, v in NOREC.items()})       # P-N1, P-N2 (addendum 5)
CPU_BOUND.update({a: v[1] for a, v in NOREC2.items()})      # P-N3, P-N4 (addendum 6)
CPU_BOUND.update({a: v[1] for a, v in NOREC3.items()})      # P-N5 (addendum 7)
SEARCH_BOUND = {R3: 0.73}                                   # x the tuned setting's kernel searches (P-R3)
ANCHOR = 24.8                                               # game-% a judged-% (PILOT.md, way 1)
PRED = {A: "A race3-16x2", B: "B race3-8x3"}                # names in frontier/results/pilot-predict.json


def files(stage):
    return sorted(glob.glob(str(REPO / f"out/{stage}/**/*.jsonl.gz"), recursive=True))


def prefix(arm, units):
    have = set()
    for f in files(STAGE[arm]):
        for r in R.read_strict(f):
            if r["setting"] == arm:
                have.add(r["unit"])
    bad = [d["rr"] for u, d in units.items() if d["rr"] < FULL and u not in have]
    return (min(bad) if bad else FULL), len(have)


def cost(rows, arm):
    g = [r for (s, _u), r in rows.items() if s == arm]
    n = len(g)
    return dict(games=n, decisions=sum(len(r["dwa"]) for r in g) / n,
                world_actions=sum(r["world_actions"] for r in g) / n,
                native_searches=sum(r["native_searches"] for r in g) / n,
                reused=sum(r["dkind"].count("r") for r in g) / max(1, sum(len(r["dkind"]) for r in g)))


def mechanism(rows, arm):
    """Picks by the proposer's rank on each path. "searched" is the ordinary and rich paths: a race in the race
    arms, the tuned setting's own comparison in the others."""
    out, blocks = Counter(), Counter()
    for (s, _u), r in rows.items():
        if s != arm or "dpick" not in r:
            continue
        for k, p, b in zip(r["dkind"], r["dpick"], r["dblk"]):
            path = "screen" if k in "Ss" else "reused" if k == "r" else "searched"
            out[(path, min(p, 3) if p >= 0 else -1)] += 1
            if path == "searched":
                blocks[b] += 1
    doc = {}
    for path in ("screen", "searched", "reused"):
        n = sum(v for (p, _k), v in out.items() if p == path)
        if n:
            doc[path] = dict(decisions=n, pick_share_by_rank=[round(out[(path, k)] / n, 4) for k in range(4)],
                             outside_the_ranked_list=round(out[(path, -1)] / n, 4))
    nb = sum(blocks.values())
    if nb:
        doc["blocks_used"] = {str(k): round(v / nb, 4) for k, v in sorted(blocks.items())}
    return doc


def timing(panel, reps=4000, seed=20261204):
    """CPU, kernel searches and world-actions of each setting of a timing sample against the tuned setting's, on a
    complete panel (every deal has every setting, no cache hit), or it refuses. Ratio of totals; deals resampled."""
    path, settings, rr_max = PANELS[panel]
    got = R.load([str(REPO / path)], list(settings), C1, 0, rr_max)        # refuses if a (setting, deal) is missing
    if any(r.get("cache_hits") for r in got.values()):
        raise SystemExit(f"{path}: cache hits in a timing sample")
    units = sorted({u for _s, u in got})
    rng = np.random.default_rng(seed)
    idx = rng.integers(len(units), size=(reps, len(units)))
    ref = np.asarray([got[(TUNED, u)]["cpu"] for u in units])
    out = {}
    for s in settings:
        if s == TUNED:
            continue
        x = np.asarray([got[(s, u)]["cpu"] for u in units])
        b = x[idx].sum(1) / ref[idx].sum(1)
        steps = [d for u in units for d in got[(s, u)]["dcpu"]]
        out[s] = dict(deals=len(units), cpu_x=float(x.sum() / ref.sum()), lo=float(np.quantile(b, 0.025)),
                      hi=float(np.quantile(b, 0.975)),
                      searches_x=sum(got[(s, u)]["native_searches"] for u in units) / sum(got[(TUNED, u)]["native_searches"] for u in units),
                      world_actions_x=sum(got[(s, u)]["world_actions"] for u in units) / sum(got[(TUNED, u)]["world_actions"] for u in units),
                      worst_step_cpu_s=max(steps), steps_over_8s=sum(d > 8 for d in steps), steps=len(steps))
    steps = [d for u in units for d in got[(TUNED, u)]["dcpu"]]
    out[TUNED] = dict(deals=len(units), cpu_s_a_game=float(ref.mean()), worst_step_cpu_s=max(steps),
                      steps_over_8s=sum(d > 8 for d in steps), steps=len(steps))
    return out


def cost_gate(x, bound):
    """A bound on a measured ratio: met at the point (addendum 3); the interval's upper end is reported."""
    if x["cpu_x"] > bound:
        return "missed"
    return "met" if x["hi"] <= bound else "met at the point; the interval's upper end is above the bound"


def shape(summary):
    """P-shape for one contrast, on the log scale and unrounded (addendum 3): idolroad's share of the summed
    collection means, and whether hajime's mean is strictly the smallest."""
    m = {c: v["point_log"] for c, v in summary["collections"].items()}
    total = sum(m.values())
    least = sorted(m, key=m.get)
    doc = dict(collection_mean_log=m, sum_log=total)
    if total <= 0:
        doc.update(verdict="no gain to apportion", idolroad_share=None)
    else:
        share = m["idolroad"] / total
        half = share > 0.5
        haj = least[0] == "hajime" and m[least[0]] < m[least[1]]
        doc.update(idolroad_share=share, more_than_half_from_idolroad=bool(half), hajime_gains_least=bool(haj),
                   least=least[0], verdict="holds" if half and haj else "fails")
    return doc


def contrast(flat, a, b, reps):
    pr = S.pairs(flat, a, b)
    t = S.tree(pr)
    out = S.summarise(t, reps=reps)
    for c, fams in t.items():
        out["collections"][c]["point_log"] = S.point(fams)
    out.update(S.wins(pr))
    return out


def show(name, out):
    per = "  ".join(f"{c} {v['point']:+.2f} [{v['lo']:+.2f}, {v['hi']:+.2f}]" for c, v in out["collections"].items())
    print(f"  {name:44s} {out['point']:+.2f} % [{out['lo']:+.2f}, {out['hi']:+.2f}]   deals {out['deals']}  wins {out['wins']} losses {out['losses']} ties {out['ties']}\n      {per}")


def main():
    argv = list(sys.argv[1:])
    opts = {}
    for k in ("--reps", "--arms", "--tag", "--stop"):
        if k in argv:
            i = argv.index(k)
            opts[k] = argv[i + 1]
            del argv[i:i + 2]
    if len(argv) != 1 or "--arms" not in opts:
        raise SystemExit(__doc__)
    bound = int(argv[0])
    reps = int(opts.get("--reps", S.REPS))
    arms = opts["--arms"].split(",")
    if any(a not in STAGE for a in arms) or len(set(arms)) != len(arms):
        raise SystemExit(f"arms must be distinct and among {list(STAGE)}")
    units = R.units_by_key(C1)
    pre = {a: prefix(a, units) for a in arms}
    for a in arms:
        print(f"  {a:18s} rows {pre[a][1]:5d}; complete below rr {pre[a][0]}")
    short = [a for a in arms if pre[a][0] < bound]
    if short:
        raise SystemExit(f"not read: {short} not complete to rr < {bound}")
    if bound in (INTERIM, FULL):
        if "--stop" in opts:
            raise SystemExit("--stop goes with a bound other than 418 or 837")
        kind = "interim" if bound == INTERIM else "final"
    else:
        if "--stop" not in opts:
            raise SystemExit("the registered bounds are 418 (interim) and 837 (final); another bound needs --stop REASON")
        if bound != min(p for p, _n in pre.values()):
            raise SystemExit(f"a stopped read is on the largest complete prefix of the named arms: rr < {min(p for p, _n in pre.values())}")
        kind = "stopped"
    stored = sorted(glob.glob(str(REPO / "out/confirm/**/*.jsonl.gz"), recursive=True))
    rows = dict(R.load(stored, [CONTROL, TUNED], C1, 0, bound))
    for a in arms:
        rows.update(R.load(files(STAGE[a]), [a], C1, 0, bound))
    flat = list(rows.values())
    panels = {p: timing(p) for p in sorted({PANEL[a] for a in arms})}
    doc = dict(kind=kind, stop_reason=opts.get("--stop"), rr_below=bound, deals=len({u for _s, u in rows}), arms=arms,
               reps=reps, contrasts={}, cost={}, timing=panels, mechanism={}, verdicts={})
    print(f"C1 rr < {bound}: {doc['deals']} deals; read: {kind}" + (f" ({opts['--stop']})" if kind == "stopped" else "")
          + ("" if kind == "final" else "; the registered final read is rr < 837"))
    want = [(TUNED, a) for a in arms] + [(CONTROL, a) for a in arms] + [(CONTROL, TUNED)]
    want += [p for p in ((B, A), (A, R2), (R1, R2), (R1, R3), (B, S1), (B, S1S), (S1, S2), (S1S, S2S), (R1, S1), (R3, S1S),
                         (N1, N2), (R1, N1), (B, N1), (A, N3), (B, N4), (N1, N3), (N1, N4), (N4, N3), (S2, N4), (A, N5), (N3, N5))
             if p[0] in arms and p[1] in arms]
    c = doc["contrasts"]
    for a, b in want:
        c[f"{b} vs {a}"] = contrast(flat, a, b, reps)
        show(f"{b} vs {a}", c[f"{b} vs {a}"])
    if R3 in arms:
        late = [r for r in flat if units[r["unit"]]["rr"] >= SEL_FROM]
        for a in [TUNED] + ([R1] if R1 in arms else []):
            k = f"{R3} vs {a}, rr >= {SEL_FROM}"
            c[k] = contrast(late, a, R3, reps)
            show(k, c[k])
    t = cost(rows, TUNED)
    print("logical cost a game on these deals (exact, any machine):")
    for arm in [CONTROL, TUNED] + arms:
        x = doc["cost"][arm] = cost(rows, arm)
        x.update(world_actions_x=x["world_actions"] / t["world_actions"], searches_x=x["native_searches"] / t["native_searches"])
        print(f"  {arm:18s} decisions {x['decisions']:.1f}  world-actions {x['world_actions']:.0f} ({x['world_actions_x']:.3f} x tuned)  "
              f"searches {x['native_searches']:.0f} ({x['searches_x']:.3f} x)  reused {x['reused']:.3f}")
    print("CPU from the same-machine timing samples (ratio of totals to the tuned setting's, deals resampled):")
    for arm in arms:
        x = panels[PANEL[arm]][arm]
        print(f"  {arm:18s} CPU x {x['cpu_x']:.4f} [{x['lo']:.4f}, {x['hi']:.4f}] on {x['deals']} deals  searches x {x['searches_x']:.3f}  "
              f"worst step {x['worst_step_cpu_s']:.1f} CPU-s, {x['steps_over_8s']} of {x['steps']} steps over 8 CPU-s "
              f"(tuned: {panels[PANEL[arm]][TUNED]['worst_step_cpu_s']:.1f}, {panels[PANEL[arm]][TUNED]['steps_over_8s']} of {panels[PANEL[arm]][TUNED]['steps']})")
    for arm in arms:
        doc["mechanism"][arm] = mechanism(rows, arm)
        print(f"  {arm}: {json.dumps(doc['mechanism'][arm])}")
    v = doc["verdicts"]

    def gate(arm, score_ok, what):
        x = panels[PANEL[arm]][arm]
        g = cost_gate(x, CPU_BOUND[arm])
        return dict(score_part=what, score_holds=bool(score_ok), cpu_bound=CPU_BOUND[arm], cpu_x=x["cpu_x"], cpu_lo=x["lo"],
                    cpu_hi=x["hi"], cost_part=g, holds=bool(score_ok and g != "missed"))

    if A in arms:
        x = c[f"{A} vs {TUNED}"]
        v["P-A"] = gate(A, x["point_x"] >= 1.0 and x["lo_x"] > 0, "point >= +1 % and the lower end > 0")
    if B in arms:
        x = c[f"{B} vs {TUNED}"]
        v["P-B"] = gate(B, x["point_x"] >= 0, "point >= 0 (a point-based gate)")
        v["P-B"]["dominates"] = bool(x["lo_x"] > 0 and v["P-B"]["cost_part"] != "missed")
    if A in arms or B in arms:
        sh = {a: shape(c[f"{a} vs {TUNED}"]) for a in (A, B) if a in arms}
        v["P-shape"] = dict(by_arm=sh, holds=bool(A in arms and B in arms and all(s["verdict"] == "holds" for s in sh.values())),
                            note="holds only if it holds for both race arms (addendum 3)")
        pred = json.loads((REPO / "frontier/results/pilot-predict.json").read_text())
        for a in (A, B):
            if a in arms:
                p = ANCHOR * pred[PRED[a]]["collection_equal"]
                v[f"Transfer ({a})"] = dict(measured_pct=c[f"{a} vs {TUNED}"]["point_x"], predicted_pct_by_the_anchor=p,
                                            transfer=c[f"{a} vs {TUNED}"]["point_x"] / p)
        v["P-mech (descriptive)"] = {a: doc["mechanism"][a].get("searched") for a in (A, B) if a in arms}
    if R1 in arms:
        x = c[f"{R1} vs {TUNED}"]
        v["P-R1"] = gate(R1, x["point_x"] >= -1.0, "point >= -1 % (a point-based gate)")
    if R2 in arms:
        x = c[f"{R2} vs {TUNED}"]
        v["P-R2"] = gate(R2, x["point_x"] >= 1.0 and x["lo_x"] > 0, "point >= +1 % and the lower end > 0")
    if R3 in arms:
        x = c[f"{R3} vs {TUNED}"]
        sx = doc["cost"][R3]["searches_x"]
        v["P-R3"] = dict(score_part="point >= -0.5 % against the tuned setting (a point-based gate)",
                         score_holds=bool(x["point_x"] >= -0.5), searches_bound=SEARCH_BOUND[R3], searches_x=sx,
                         cost_part="met" if sx <= SEARCH_BOUND[R3] else "missed",
                         holds=bool(x["point_x"] >= -0.5 and sx <= SEARCH_BOUND[R3]),
                         late_deals_point=c[f"{R3} vs {TUNED}, rr >= {SEL_FROM}"]["point_x"])
        if R1 in arms:
            v["P-R3"]["higher_than_reuse_tuned"] = bool(c[f"{R3} vs {R1}"]["point_x"] > 0)
            v["P-R3"]["higher_than_reuse_tuned_late_deals"] = bool(c[f"{R3} vs {R1}, rr >= {SEL_FROM}"]["point_x"] > 0)
    for arm in arms:
        if arm in STACK:                                    # addendum 4: exploratory arms with their own lines
            name, _cpu, vs_tuned, vs_control = STACK[arm]
            x, y = c[f"{arm} vs {TUNED}"], c[f"{arm} vs {CONTROL}"]
            ok = x["point_x"] >= vs_tuned and y["point_x"] >= vs_control and y["lo_x"] > 0
            v[f"{name} ({arm}; stage 2, exploratory)"] = dict(
                gate(arm, ok, f"point >= {vs_tuned:+.1f} % against the tuned setting; against the control point >= "
                              f"{vs_control:+.1f} % and the lower end > 0"),
                against_tuned_holds=bool(x["point_x"] >= vs_tuned),
                against_control_holds=bool(y["point_x"] >= vs_control and y["lo_x"] > 0))
    for arm in arms:
        if arm in NOREC:                                    # addendum 5: exploratory arms, with the chord
            name, _cpu, vs_tuned = NOREC[arm]
            x = c[f"{arm} vs {TUNED}"]
            g = gate(arm, x["point_x"] >= vs_tuned, f"point >= {vs_tuned:+.1f} % against the tuned setting (a point-based gate)")
            chord = CONTROL_VS_TUNED * (1 - g["cpu_x"]) / (1 - CONTROL_CPU_X)
            v[f"{name} ({arm}; stage 2, exploratory)"] = dict(g, chord_at_its_cpu=chord, above_the_chord=bool(x["point_x"] > chord),
                                                             interval_above_the_chord=bool(x["lo_x"] > chord))
    for arm in arms:
        if arm in NOREC2:                                   # addendum 6: exploratory arms, with the chord
            name, _cpu, vs_tuned, vs_control = NOREC2[arm]
            x, y = c[f"{arm} vs {TUNED}"], c[f"{arm} vs {CONTROL}"]
            ok = x["point_x"] >= vs_tuned and (vs_control is None or y["point_x"] >= vs_control)
            g = gate(arm, ok, f"point >= {vs_tuned:+.1f} % against the tuned setting"
                              + ("" if vs_control is None else f" and point >= {vs_control:+.1f} % against the control"))
            chord = CONTROL_VS_TUNED * (1 - g["cpu_x"]) / (1 - CONTROL_CPU_X)
            race = A if arm == N3 else B
            v[f"{name} ({arm}; stage 2, exploratory)"] = dict(
                g, chord_at_its_cpu=chord, above_the_chord=bool(x["point_x"] > chord),
                interval_above_the_chord=bool(x["lo_x"] > chord),
                against_its_race=c[f"{arm} vs {race}"]["point_x"] if f"{arm} vs {race}" in c else None,
                n1_against_tuned=c[f"{N1} vs {TUNED}"]["point_x"] if f"{N1} vs {TUNED}" in c else None)
    for arm in arms:
        if arm in NOREC3:                                   # addendum 7
            name, _cpu, vs_tuned, vs_a = NOREC3[arm]
            x = c[f"{arm} vs {TUNED}"]
            ya = c.get(f"{arm} vs {A}")
            ok = x["point_x"] >= vs_tuned and ya is not None and ya["point_x"] >= vs_a
            g = gate(arm, ok, f"point >= {vs_tuned:+.1f} % against the tuned setting and >= {vs_a:+.1f} % against "
                              f"arm A (read with A)")
            v[f"{name} ({arm}; stage 2, exploratory)"] = dict(g, against_a=None if ya is None else ya["point_x"])
    for k, val in v.items():
        print(f"{k}: {json.dumps(val)}")
    tag = "-" + "+".join(arms) + (f"-{opts['--tag']}" if "--tag" in opts else "")
    OUT_DIR.mkdir(exist_ok=True)
    out = OUT_DIR / f"pilot-read-{bound}{tag}.json"
    out.write_text(json.dumps(doc, indent=1) + "\n")
    with open(LOG, "a") as fh:
        fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {kind} rr<{bound} arms {','.join(arms)} reps {reps}"
                 + (f" stop: {opts['--stop']}" if kind == "stopped" else "") + f" -> {out.name}\n")


if __name__ == "__main__":
    sys.exit(main())
