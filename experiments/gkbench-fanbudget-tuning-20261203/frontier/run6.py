"""run6.py: turn-plan reuse (sim.carry) on the bank: how much of a turn's later decisions the first decision's
search has already settled, and what the frontier looks like when those decisions are not searched again.

    run6.py [REPS]
"""
import collections
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sim                                  # noqa: E402

reps = int(sys.argv[1]) if len(sys.argv) > 1 else 8
fit = json.load(open(sim.REPO / "out/frontier/mixfit.json"))
cross = {0: fit["half1"], 1: fit["half0"]}
T = sim.fanbudget(dict(sim.TUNED))
st = collections.defaultdict(collections.Counter)
S = sim.with_screen
R = lambda k, looks, z=1.0: S(sim.mrace(k, looks, z, cross))          # noqa: E731
rules = {
    "control": sim.fanbudget(dict(sim.DEFAULTS)),
    "tuned": T,
    "control + reuse": sim.carry(sim.fanbudget(dict(sim.DEFAULTS))),
    "tuned + reuse": sim.carry(T, stats=st["tuned"]),
    "tuned + reuse + 8 new": sim.carry(T, fresh=8),
    "tuned + reuse + 16 new": sim.carry(T, fresh=16),
    "S+top2x48 + reuse": sim.carry(S(sim.fix(2, 48))),
    "S+top2x64 + reuse": sim.carry(S(sim.fix(2, 64))),
    "S+top2x64": S(sim.fix(2, 64)),
    "race3 16/32": R(3, (16, 32)),
    "race3 16/32 + reuse": sim.carry(R(3, (16, 32)), stats=st["race3"]),
    "race3 16/32 + reuse + 8 new": sim.carry(R(3, (16, 32)), fresh=8),
    "race3 16/32/48 + reuse": sim.carry(R(3, (16, 32, 48))),
    "race4 16/32 + reuse": sim.carry(R(4, (16, 32))),
    "race4 16/32/48 + reuse": sim.carry(R(4, (16, 32, 48))),
    "race4 16/32/64 + reuse": sim.carry(R(4, (16, 32, 64))),
    "race5 16/32/64 + reuse": sim.carry(R(5, (16, 32, 64))),
    "race3 8/16/24 + reuse": sim.carry(R(3, (8, 16, 24))),
    "race3 8/16 + reuse": sim.carry(R(3, (8, 16))),
    "race4 16/32/64": R(4, (16, 32, 64)),
}
t0 = time.time()
rows, names, wa, val, _t = sim.run(rules, reps=reps, seed=21)
np.savez_compressed(sim.REPO / "out/frontier/run6.npz", names=np.array(names), wa=wa, val=val)
cont = np.array([bool(r.get("cont")) for r in rows])
cost = np.array([r["c"] for r in rows])
j0 = names.index("tuned")
print(f"{len(rows)} states, {reps} repetitions, {time.time() - t0:.0f} s")
print(f"decisions that follow another in the same turn with nothing revealed: {cont.mean():.3f} of decisions, "
      f"{(wa[j0] * cost)[cont].sum() / (wa[j0] * cost).sum():.3f} of the tuned setting's CPU")
for nm, c in st.items():
    n = c["carried"]
    print(f"  {nm}: reused decisions {n / reps / len(rows):.3f} of all; votes unanimous {c['unanimous'] / n:.3f}; the most voted move is one of the proposer's first two "
          f"{c['vote_top_in_proposer_top2'] / n:.3f}; the voted pair is the proposer's pair {c['pair_is_proposer_top2'] / n:.3f}")
sim.show(sim.table(rows, names, wa, val, ref="tuned"), "all decisions; gain over the tuned setting")
g = 100 * (val / val[j0] - 1)
print("\njudged gain on the reused decisions alone, and on the others (% a decision of that kind)")
for j, nm in enumerate(names):
    print(f"  {nm:32s} reused {g[j][cont].mean():+.3f}   others {g[j][~cont].mean():+.3f}")
sets = sorted({r["set"] for r in rows})
print("\nby collection: " + " | ".join(sets))
for j, nm in enumerate(names):
    print(f"  {nm:32s} " + " | ".join(f"{g[j][np.array([r['set'] == s for r in rows])].mean():+.3f}" for s in sets))
