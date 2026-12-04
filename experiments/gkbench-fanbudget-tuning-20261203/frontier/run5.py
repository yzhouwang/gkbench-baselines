"""run5.py: races on the two-scale posterior, cross-fitted (a state's prior is fitted on the other half of the
questions), against the tuned emulation. Usage: run5.py [reps]"""
import json
import sys
import time

import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import sim

reps = int(sys.argv[1]) if len(sys.argv) > 1 else 8
fit = json.load(open(sim.REPO / "out/frontier/mixfit.json"))
X = {0: fit["half1"], 1: fit["half0"]}                 # a state of half 0 uses the prior fitted on half 1
W = sim.with_screen
R = {"top1": sim.r_top1, "control": sim.fanbudget(sim.DEFAULTS), "tuned": sim.fanbudget(sim.TUNED)}
for n in (16, 32, 64):
    R[f"S+top2x{n}"] = W(sim.fix(2, n))
    R[f"S+mpost top2x{n}"] = W(sim.mrace(2, (n,), 9, X))
for k in (3, 4):
    for n in (12, 16, 20, 24, 32):
        R[f"S+mpost top{k}x{n}"] = W(sim.mrace(k, (n,), 9, X))
LOOKS = ((16, 32), (8, 16, 32), (8, 16, 24), (8, 16), (12, 24), (16, 24), (16, 32, 48), (16, 32, 64), (8, 16, 32, 64), (8, 16, 24, 32))
for k in (2, 3, 4, 5):
    for looks in LOOKS:
        for z in (1.0, 1.5, 2.0, 2.5):
            R[f"S+mrace top{k} " + "/".join(map(str, looks)) + f" z{z}"] = W(sim.mrace(k, looks, z, X))
for L in (2.0, 3.0, 4.0, 5.0):
    for looks in ((16, 32), (8, 16, 32), (8, 16, 24), (16, 32, 64), (12, 24)):
        for z in (1.5, 2.0):
            R[f"S+mrace l>-{L} max5 " + "/".join(map(str, looks)) + f" z{z}"] = W(sim.mrace(5, looks, z, X, lmin=L))
t = time.time()
rows, names, wa, val, types = sim.run(R, reps=reps, types_ref="tuned")
print(f"{len(rows)} states, {len(names)} rules, {reps} repetitions, {time.time()-t:.0f} s")
np.savez_compressed(sim.REPO / "out/frontier/run5.npz", names=np.array(names), wa=wa, val=val)
json.dump({n: t for n, t in zip(names, types)}, open(sim.REPO / "out/frontier/run5-types.json", "w"))
tab = sim.table(rows, names, wa, val, ref="tuned")
tab.sort(key=lambda t: t["cpu_x"])
sim.show(tab, "all states; reference = the tuned setting's emulation; sorted by CPU")
