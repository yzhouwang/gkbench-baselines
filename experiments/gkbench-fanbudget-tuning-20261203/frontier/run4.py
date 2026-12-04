"""run4.py: the leading rules in detail: with the tuned screen path kept, with shrunk scores, and by stratum.
Usage: run4.py [reps]"""
import json
import sys
import time

import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import sim

reps = int(sys.argv[1]) if len(sys.argv) > 1 else 8
W = sim.with_screen
R = {"top1": sim.r_top1, "control": sim.fanbudget(sim.DEFAULTS), "tuned": sim.fanbudget(sim.TUNED)}
for n in (16, 24, 32, 48, 64):
    R[f"S+top2x{n}"] = W(sim.fix(2, n))
for n in (12, 16, 20, 24, 32):
    R[f"S+top3x{n}"] = W(sim.fix(3, n))
for k in (3, 4):
    for looks in ((16, 32), (8, 16, 32), (8, 16, 24, 32), (16, 32, 48), (16, 32, 64), (8, 16), (8, 16, 24), (16, 24), (12, 24), (8, 24)):
        for z in (0.5, 1.0, 1.5, 2.0):
            R[f"S+race top{k} " + "/".join(map(str, looks)) + f" z{z}"] = W(sim.race(k, looks, z))
for k in (3, 4):
    for looks in ((16, 32), (8, 16, 32), (16, 32, 64), (8, 16, 24), (12, 24)):
        for z in (1.0, 1.5, 2.0):
            for g, t in ((0.02, 0.05), (0.01, 0.05), (0.02, 0.1), (0.05, 0.1)):
                R[f"S+brace top{k} " + "/".join(map(str, looks)) + f" z{z} g{g} t{t}"] = W(sim.brace(k, looks, z, g, t))
for n in (16, 32):
    for g, t in ((0.02, 0.05), (0.01, 0.05), (0.02, 0.1), (0.05, 0.1)):
        R[f"S+top2x{n} shrink g{g} t{t}"] = W(sim.shrink(n, g, t))
        R[f"S+top3x{n} shrink g{g} t{t}"] = W(sim.shrink(n, g, t, k=3))
t = time.time()
rows, names, wa, val, types = sim.run(R, reps=reps, types_ref="tuned")
print(f"{len(rows)} states, {len(names)} rules, {reps} repetitions, {time.time()-t:.0f} s")
np.savez_compressed(sim.REPO / "out/frontier/run4.npz", names=np.array(names), wa=wa, val=val)
json.dump({n: t for n, t in zip(names, types)}, open(sim.REPO / "out/frontier/run4-types.json", "w"))
tab = sim.table(rows, names, wa, val, ref="tuned")
tab.sort(key=lambda t: t["cpu_x"])
sim.show(tab, "all states; reference = the tuned setting's emulation; sorted by CPU")
