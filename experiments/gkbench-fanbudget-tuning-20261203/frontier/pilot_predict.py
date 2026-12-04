"""pilot_predict.py: what the simulator says about the pilot's two arms, with the prior the player uses
(policy.DEFAULTS' rounded constants) and with the cross-fitted priors. Written before any pilot game.

    pilot_predict.py [REPS]
"""
import collections
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import sim                                  # noqa: E402
from fbtune.policy import DEFAULTS as PD    # noqa: E402

reps = int(sys.argv[1]) if len(sys.argv) > 1 else 16
used = dict(gamma=PD["race_gamma"], drink_offset=PD["race_drink"], w=PD["race_w"], tau1=PD["race_tau1"], tau2=PD["race_tau2"])
fit = json.load(open(sim.REPO / "out/frontier/mixfit.json"))
cross = {0: fit["half1"], 1: fit["half0"]}          # a state's half -> the prior fitted on the other half
picks = collections.defaultdict(collections.Counter)


def counted(name, f):
    def g(d, r, ctx):
        c = f(d, r, ctx)
        picks[name][("screen" if r["neff"] < sim.TUNED["low_gate"] else "race", min(c, 3))] += 1
        return c
    return g


rules = {
    "control": sim.fanbudget(dict(sim.DEFAULTS)),
    "tuned": counted("tuned", sim.fanbudget(dict(sim.TUNED))),
    "A race3-16x2": counted("A", sim.with_screen(sim.mrace(3, (16, 32), 1.0, used))),
    "B race3-8x3": counted("B", sim.with_screen(sim.mrace(3, (8, 16, 24), 1.0, used))),
    "A cross-fitted": sim.with_screen(sim.mrace(3, (16, 32), 1.0, cross)),
    "B cross-fitted": sim.with_screen(sim.mrace(3, (8, 16, 24), 1.0, cross)),
}
rows, names, wa, val, _t = sim.run(rules, reps=reps, seed=11)
cost = np.array([r["c"] for r in rows])
j0 = names.index("tuned")
sets = sorted({r["set"] for r in rows})
qs = sorted({r["q"] for r in rows})
qi = {q: np.array([i for i, r in enumerate(rows) if r["q"] == q]) for q in qs}
qset = {q: rows[qi[q][0]]["set"] for q in qs}
rng = np.random.default_rng(3)


def stat(j, idx_by_q):
    """Collection-equal mean over the collections of the mean judged gain a decision (%), and the pooled mean."""
    per = {}
    for s in sets:
        ii = np.concatenate([idx_by_q[q] for q in idx_by_q if qset[q] == s] or [np.array([], dtype=int)])
        if len(ii):
            per[s] = 100 * (val[j, ii] / val[j0, ii] - 1).mean()
    allq = np.concatenate(list(idx_by_q.values()))
    return float(np.mean(list(per.values()))), float(100 * (val[j, allq] / val[j0, allq] - 1).mean()), per


out = {}
print(f"{len(rows)} states, {len(qs)} questions, {reps} repetitions; judged gain over the tuned setting, % a decision")
print("rule: world-actions x tuned, CPU x tuned | collection-equal [95 %] | pooled [95 %] | " + " | ".join(sets))
for j, nm in enumerate(names):
    ce, po, per = stat(j, qi)
    bs = []
    for _ in range(2000):
        # resample questions within each collection
        samp = {}
        for s in sets:
            mine = [q for q in qs if qset[q] == s]
            for k, q in enumerate(rng.choice(mine, size=len(mine))):
                samp[(s, k)] = qi[q]
        per_b = {}
        for (s, _k), ii in samp.items():
            per_b.setdefault(s, []).append(ii)
        ces = [100 * (val[j, np.concatenate(v)] / val[j0, np.concatenate(v)] - 1).mean() for v in per_b.values()]
        allq = np.concatenate([np.concatenate(v) for v in per_b.values()])
        bs.append((np.mean(ces), 100 * (val[j, allq] / val[j0, allq] - 1).mean()))
    bs = np.array(bs)
    lo, hi = np.quantile(bs, [0.025, 0.975], axis=0)
    w = wa[j].sum() / wa[j0].sum()
    c = (wa[j] * cost).sum() / (wa[j0] * cost).sum()
    print(f"  {nm:18s} {w:.2f} {c:.2f} | {ce:+.3f} [{lo[0]:+.3f}, {hi[0]:+.3f}] | {po:+.3f} [{lo[1]:+.3f}, {hi[1]:+.3f}] | " + " | ".join(f"{per[s]:+.3f}" for s in sets))
    out[nm] = dict(wa_x=float(w), cpu_x=float(c), collection_equal=ce, ce_lo=float(lo[0]), ce_hi=float(hi[0]), pooled=po,
                   pooled_lo=float(lo[1]), pooled_hi=float(hi[1]), by_collection=per)
print("\nquestions a collection:", {s: sum(1 for q in qs if qset[q] == s) for s in sets})
print("picks by rank (share of the path's decisions): 1st / 2nd / 3rd")
for nm, c in picks.items():
    for path in ("screen", "race"):
        n = sum(v for (p, _k), v in c.items() if p == path)
        if n:
            print(f"  {nm:6s} {path:6s} share of decisions {n / sum(c.values()):.3f}: " + " / ".join(f"{c[(path, k)] / n:.3f}" for k in range(3)))
    out.setdefault("picks", {})[nm] = {f"{p}:{k}": v for (p, k), v in c.items()}
json.dump(out, open(sim.REPO / "out/frontier/pilot-predict.json", "w"), indent=1)
