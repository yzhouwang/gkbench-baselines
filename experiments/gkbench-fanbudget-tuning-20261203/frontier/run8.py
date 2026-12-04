"""run8.py: races whose later looks keep at most two moves (a bound on a decision's largest cost), cross-fitted,
against the tuned emulation and the pilot's two arms. Usage: run8.py [reps]"""
import json
import sys
import time

import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import sim

reps = int(sys.argv[1]) if len(sys.argv) > 1 else 8
fit = json.load(open(sim.REPO / "out/frontier/mixfit.json"))
X = {0: fit["half1"], 1: fit["half0"]}
W = sim.with_screen
R = {"top1": sim.r_top1, "control": sim.fanbudget(sim.DEFAULTS), "tuned": sim.fanbudget(sim.TUNED)}
for k in (3, 4):
    for looks in ((16, 32), (8, 16, 24), (8, 16, 24, 32), (8, 16, 32), (16, 32, 48)):
        name = f"S+mrace top{k} " + "/".join(map(str, looks)) + " z1.0"
        R[name] = W(sim.mrace(k, looks, 1.0, X))
        R[name + " keep2"] = W(sim.mrace(k, looks, 1.0, X, keep_max=2))
t = time.time()
rows, names, wa, val, types = sim.run(R, reps=reps, types_ref="tuned")
print(f"{len(rows)} states, {len(names)} rules, {reps} repetitions, {time.time()-t:.0f} s")
np.savez_compressed(sim.REPO / "out/frontier/run8.npz", names=np.array(names), wa=wa, val=val)
tab = sim.table(rows, names, wa, val, ref="tuned")
tab.sort(key=lambda t: t["cpu_x"])
sim.show(tab, "all states; reference = the tuned setting's emulation; sorted by CPU")
# the largest decisions: world-actions and CPU (world-actions times the state's own CPU a world-action), as the
# mean over repetitions in each state; the worst step is governed by the most expensive states
c = np.array([r["c"] for r in rows])
j0 = names.index("tuned")
print("\nlargest decisions (state means over repetitions): world-actions 99th centile and maximum; CPU 99th, 99.9th centile and maximum x the tuned setting's")
for j, nme in enumerate(names):
    w, cp, c0 = wa[j], wa[j] * c, wa[j0] * c
    print(f"  {nme:44s} {np.percentile(w, 99):6.0f} {w.max():6.0f}   {np.percentile(cp, 99) / np.percentile(c0, 99):5.2f} "
          f"{np.percentile(cp, 99.9) / np.percentile(c0, 99.9):5.2f} {cp.max() / c0.max():5.2f}")
