"""recon_read.py OUT.json [OUT2.json ...] [--join TRANSPLANT.json ...]: what the reconciling bench measured.

Every variant reconciles the same first searches (same worlds, same seed), so a difference between two variants at
one decision and seed is the reconciling step's alone. Per variant:

  cost      kernel searches and CPU of the reconciling step against the frozen step's, and the whole call's CPU
            (first searches + reconciling) against the frozen call's
  pick      how often the candidate with the larger sum is the frozen step's at the same seed
  lost      the reference for "which candidate is better" at a decision and seed is the mean sum of the OTHER seeds
            (same worlds, other searches), once under the frozen step and once under the variant itself; lost is
            reference(best) - reference(picked), in % of the decision's mean first-search score. The worlds are the
            same at every seed, so this prices search luck and the reconciling rule, not the sample of worlds.
  bias      the two references' own choices (all seeds) against each other: a variant that prefers other moves
            systematically shows here, and the bench cannot say which reference is right
  luck      variance over seeds of the decision's mean difference between the candidates, against the frozen step's

"none" is no reconciling at all: the first searches' own scores. Intervals: deals resampled (4,000 draws).
"""
import json
import sys

import numpy as np


def main():
    argv = sys.argv[1:]
    join = []
    if "--join" in argv:
        i = argv.index("--join")
        argv, join = argv[:i], argv[i + 1:]
    rows, seeds, fallbacks = [], None, 0
    for f in argv:
        d = json.load(open(f))
        rows += d["rows"]
        seeds = d["seeds"]
        fallbacks += d["fallbacks"]
    S = seeds
    names = ["none"] + list(rows[0]["v"])
    units = sorted({r["unit"] for r in rows})
    print(f"{len(rows)} ordinary two-candidate decisions of {len(units)} deals, {S} seeds; seed 0 under the frozen step gives the "
          f"game's sums in {sum(r['frozen_seed_reproduces'] for r in rows)} of {len(rows)}; search fallbacks {fallbacks}")
    if join:
        other = {}
        for f in join:
            for r in json.load(open(f))["rows"]:
                other[(r["unit"], r["decision"])] = r
        both = [(r, other[(r["unit"], r["decision"])]) for r in rows if (r["unit"], r["decision"]) in other]
        k = min(S, min(len(o["own"]) for _r, o in both)) if both else 0
        same_own = sum(r["own"][:k] == o["own"][:k] for r, o in both)
        same_rec = sum(r["v"]["full"]["vec"][:k] == o["r0"][:k] for r, o in both)
        print(f"joined with the transplant probe: {len(both)} decisions in both; first searches equal in {same_own}, "
              f"the frozen step's reconciled scores equal in {same_rec}")
    recs = []
    for r in rows:
        own = np.array(r["own"], dtype=float)                       # [seed][root][world]
        m, n = own.mean(), own.shape[2]
        vec = {"none": own}
        vec.update({k: np.array(v["vec"], dtype=float) for k, v in r["v"].items()})
        first = np.array([x["cpu"] for x in r["first"]])
        fs = np.array([x["searches"] for x in r["first"]])
        rec = dict(unit=r["unit"], first_cpu=float(first.sum()), first_searches=float(fs.sum()))
        full = vec["full"]
        sums = {k: v.sum(axis=2) / (n * m) for k, v in vec.items()}   # [seed][root], in units of the mean score
        for k in names:
            v = r["v"].get(k)
            rec["cpu_" + k] = float(np.sum(v["cpu"])) if v else 0.0
            rec["s_" + k] = float(np.sum(v["searches"])) if v else 0.0
            rec["rep_" + k] = float(np.sum(v["replays"])) if v else 0.0
            rec["filt_" + k] = float(np.sum(v["filtered"])) if v else 0.0
            rec["nodes_" + k] = float(np.sum(v["nodes"])) if v else 0.0
            sv, sf = sums[k], sums["full"]
            got, gotf = sv.argmax(axis=1), sf.argmax(axis=1)
            rec["same_" + k] = float((got == gotf).mean())
            lost_f, lost_s, lostfull_s = [], [], []
            for s in range(S):
                o = [x for x in range(S) if x != s]
                ref_f, ref_s = sf[o].mean(axis=0), sv[o].mean(axis=0)
                lost_f.append(ref_f.max() - ref_f[got[s]])
                lost_s.append(ref_s.max() - ref_s[got[s]])
                lostfull_s.append(ref_s.max() - ref_s[gotf[s]])
            rec["lostF_" + k], rec["lostS_" + k], rec["lostFullS_" + k] = (float(np.mean(x)) for x in (lost_f, lost_s, lostfull_s))
            D = sv[:, 0] - sv[:, 1]
            rec["luck_" + k] = float(D.var(ddof=1))
            rec["level_" + k] = float(vec[k].mean() / full.mean())
            af, av = sf.mean(axis=0), sv.mean(axis=0)
            rec["bias_" + k] = float(af.argmax() != av.argmax())
            rec["biasgap_" + k] = float(abs(af[0] - af[1])) if af.argmax() != av.argmax() else 0.0
            rec["gap_" + k] = float(abs(av[0] - av[1]))
        recs.append(rec)
    by = {u: [d for d in recs if d["unit"] == u] for u in units}
    rng = np.random.default_rng(20261204)
    draws = [[d for i in rng.integers(len(units), size=len(units)) for d in by[units[i]]] for _ in range(4000)]

    def stat(g, k):
        mm = lambda key: float(np.mean([d[key] for d in g]))        # noqa: E731
        tot = lambda key: float(np.sum([d[key] for d in g]))        # noqa: E731
        div = lambda x, y: x / y if y else float("nan")             # noqa: E731
        return (div(tot("s_" + k), tot("s_full")), div(tot("cpu_" + k), tot("cpu_full")),
                div(tot("first_cpu") + tot("cpu_" + k), tot("first_cpu") + tot("cpu_full")),
                mm("same_" + k), 100 * mm("lostF_" + k), 100 * (mm("lostF_" + k) - mm("lostF_full")),
                100 * mm("lostS_" + k), 100 * (mm("lostS_" + k) - mm("lostFullS_" + k)),
                div(mm("luck_" + k), mm("luck_full")), mm("level_" + k), mm("bias_" + k), 100 * mm("biasgap_" + k))

    heads = ("searches x", "recon CPU x", "call CPU x", "same pick", "lost (frozen ref) %", "  - frozen's", "lost (own ref) %",
             "  - frozen's", "luck var x", "level", "refs differ", "gap there %")
    print(f"\nfirst searches: {np.sum([d['first_searches'] for d in recs]) / len(recs) / S:.1f} kernel searches and "
          f"{np.sum([d['first_cpu'] for d in recs]) / len(recs) / S:.2f} CPU-s a decision and seed; the frozen reconciling: "
          f"{np.sum([d['s_full'] for d in recs]) / len(recs) / S:.1f} searches and {np.sum([d['cpu_full'] for d in recs]) / len(recs) / S:.2f} CPU-s "
          f"({np.sum([d['cpu_full'] for d in recs]) / (np.sum([d['cpu_full'] for d in recs]) + np.sum([d['first_cpu'] for d in recs])):.3f} of the call)")
    out = {}
    for k in names:
        pt = np.array(stat(recs, k))
        bs = np.array([stat(g, k) for g in draws])
        lo, hi = np.nanquantile(bs, 0.025, axis=0), np.nanquantile(bs, 0.975, axis=0)
        out[k] = (pt, lo, hi)
        print(f"\n{k}")
        for h, a, b, c in zip(heads, pt, lo, hi):
            print(f"  {h:22s} {a:8.3f}  [{b:.3f}, {c:.3f}]")
        extra = []
        if np.sum([d["rep_" + k] for d in recs]):
            extra.append(f"replays a decision and seed {np.sum([d['rep_' + k] for d in recs]) / len(recs) / S:.1f}")
        if np.sum([d["nodes_" + k] for d in recs]):
            extra.append(f"conflict nodes {np.sum([d['nodes_' + k] for d in recs]) / len(recs) / S:.2f}, decided without the comparison "
                         f"{np.sum([d['filt_' + k] for d in recs]) / max(1, np.sum([d['nodes_' + k] for d in recs])):.3f}")
        if extra:
            print("  " + "; ".join(extra))
    print("\nsummary (point values): variant, call CPU x, same pick, lost by the frozen reference minus the frozen step's [interval], by its own reference minus the frozen step's [interval]")
    for k in names:
        pt, lo, hi = out[k]
        print(f"  {k:8s} {pt[2]:.3f}  {pt[3]:.3f}  {pt[5]:+.3f} [{lo[5]:+.3f}, {hi[5]:+.3f}]  {pt[7]:+.3f} [{lo[7]:+.3f}, {hi[7]:+.3f}]")


if __name__ == "__main__":
    main()
