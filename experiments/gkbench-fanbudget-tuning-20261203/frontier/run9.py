"""run9.py: the low end. Races of two and three candidates with short looks, capped and not, at several stopping
thresholds, cross-fitted, against the tuned emulation: which race is the best one below 0.7 x the tuned setting's
CPU (before reuse). Usage: run9.py [reps]"""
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
for k, looks, z, cap in (
        (3, (8, 16, 24), 1.0, None), (3, (8, 16, 24), 1.0, 2),          # B and its capped form (run8)
        (3, (8, 16), 1.0, None), (3, (8, 16), 1.0, 2), (3, (8, 16), 0.5, 2),
        (3, (8, 24), 1.0, 2), (3, (8, 16, 32), 1.0, 2), (3, (8, 16, 24), 0.5, 2), (3, (8, 16, 24), 1.5, 2),
        (3, (4, 8, 16), 1.0, 2), (3, (4, 8, 16, 24), 1.0, 2), (3, (4, 12, 24), 1.0, 2),
        (2, (8, 16), 1.0, None), (2, (8, 16, 24), 1.0, None), (2, (8, 16, 32), 1.0, None), (2, (8, 16, 24), 0.5, None),
        (4, (8, 16, 24), 1.0, 2), (4, (4, 8, 16, 24), 1.0, 2), (4, (8, 16), 1.0, 2)):
    name = f"S+mrace top{k} " + "/".join(map(str, looks)) + f" z{z}" + (f" keep{cap}" if cap else "")
    R[name] = W(sim.mrace(k, looks, z, X, keep_max=cap))
t = time.time()
rows, names, wa, val, types = sim.run(R, reps=reps, types_ref="tuned")
print(f"{len(rows)} states, {len(names)} rules, {reps} repetitions, {time.time()-t:.0f} s")
np.savez_compressed(sim.REPO / "out/frontier/run9.npz", names=np.array(names), wa=wa, val=val)
tab = sim.table(rows, names, wa, val, ref="tuned")
tab.sort(key=lambda t: t["cpu_x"])
sim.show(tab, "all states; reference = the tuned setting's emulation; sorted by CPU")
