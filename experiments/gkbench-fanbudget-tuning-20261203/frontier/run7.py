"""run7.py: the search's own votes as the menu (sim.votemenu), alone and with turn-plan reuse.

    run7.py [REPS]
"""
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
S = sim.with_screen
R = lambda k, looks, z=1.0: S(sim.mrace(k, looks, z, cross))          # noqa: E731
rules = {"control": sim.fanbudget(dict(sim.DEFAULTS)), "tuned": T, "race3 16/32": R(3, (16, 32))}
for n in (16, 24, 32, 48):
    rules[f"votes2 x{n}"] = sim.votemenu(n, 2)
    rules[f"S+votes2 x{n}"] = S(sim.votemenu(n, 2))
    rules[f"S+votes2 x{n} + reuse"] = sim.carry(S(sim.votemenu(n, 2)))
for n in (16, 24, 32):
    rules[f"S+votes3 x{n}"] = S(sim.votemenu(n, 3))
    rules[f"S+votes3 x{n} + reuse"] = sim.carry(S(sim.votemenu(n, 3)))
    rules[f"S+votes2+first x{n}"] = S(sim.votemenu(n, 2, add_first=True))
    rules[f"S+votes2+first x{n} prior"] = S(sim.votemenu(n, 2, add_first=True, fits=cross))
    rules[f"S+votes2+first x{n} prior + reuse"] = sim.carry(S(sim.votemenu(n, 2, add_first=True, fits=cross)))
    rules[f"S+votes3 x{n} prior + reuse"] = sim.carry(S(sim.votemenu(n, 3, fits=cross)))
rules["tuned + reuse"] = sim.carry(T)
rules["race3 16/32 + reuse"] = sim.carry(R(3, (16, 32)))
t0 = time.time()
rows, names, wa, val, _t = sim.run(rules, reps=reps, seed=31)
np.savez_compressed(sim.REPO / "out/frontier/run7.npz", names=np.array(names), wa=wa, val=val)
print(f"{len(rows)} states, {reps} repetitions, {time.time() - t0:.0f} s")
sim.show(sim.table(rows, names, wa, val, ref="tuned"), "gain over the tuned setting (cost of a votes rule: one search a world plus, for each candidate, the worlds that did not vote for it)")
j0 = names.index("tuned")
g = 100 * (val / val[j0] - 1)
sets = sorted({r["set"] for r in rows})
print("\nby collection: " + " | ".join(sets) + " | collection-equal")
for j, nm in enumerate(names):
    per = [g[j][np.array([r['set'] == s for r in rows])].mean() for s in sets]
    print(f"  {nm:38s} " + " | ".join(f"{x:+.3f}" for x in per) + f" | {np.mean(per):+.3f}")
