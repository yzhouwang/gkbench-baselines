"""run2.py: the rule families, against the tuned setting's emulation. Usage: run2.py [reps] [family ...]"""
import json
import sys
import time

import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import sim

reps = int(sys.argv[1]) if len(sys.argv) > 1 else 8
want = set(sys.argv[2:])
F = {}

# reference points
F["ref"] = {"top1": sim.r_top1, "control": sim.fanbudget(sim.DEFAULTS), "tuned": sim.fanbudget(sim.TUNED),
            "ord-32": sim.fanbudget(sim.ORD32)}
F["ref"].update({f"top2x{n}": sim.fix(2, n) for n in (8, 16, 24, 32, 40, 48, 64)})

# menu width at fixed worlds
F["width"] = {f"top{k}x{n}": sim.fix(k, n) for k in (3, 4) for n in (12, 16, 20, 24, 32, 48)}
F["width"].update({f"top5x{n}": sim.fix(5, n) for n in (16, 24)})

# width where the proposer is unsure
F["gated"] = {}
for g in (2.0, 2.5, 3.0, 3.5):
    for n in (20, 24, 32):
        F["gated"][f"top3x{n} if neff>{g} else top2x32"] = sim.gated(3, n, 32, g)
for g in (0.05, 0.10, 0.15, 0.20):
    F["gated"][f"top3x32 if p3>{g} else top2x32"] = sim.gated(3, 32, 32, g, by="p3")
    F["gated"][f"top3x24 if p3>{g} else top2x32"] = sim.gated(3, 24, 32, g, by="p3")
for pm in (0.02, 0.05, 0.10):
    for km in (3, 4, 5):
        F["gated"][f"p>={pm} max{km} x32"] = sim.pmenu(pm, km, 32)
        F["gated"][f"p>={pm} max{km} budget64"] = sim.pmenu(pm, km, 0, budget=64)
        F["gated"][f"p>={pm} max{km} budget96"] = sim.pmenu(pm, km, 0, budget=96)

# halving
F["halving"] = {}
for k in (3, 4, 5, 99):
    for n1, n2 in ((8, 32), (12, 32), (16, 32), (8, 48), (16, 48), (16, 64), (8, 24), (12, 24)):
        F["halving"][f"sh top{k} {n1}>{n2}"] = sim.sh(k, n1, n2)
for pm in (0.02, 0.05):
    for k in (4, 99):
        for n1, n2 in ((8, 32), (16, 32), (16, 48)):
            F["halving"][f"sh top{k} p>={pm} {n1}>{n2}"] = sim.sh(k, n1, n2, pmin=pm)
for k1, n1, k2, n2, n3 in ((4, 8, 3, 16, 32), (5, 8, 3, 16, 32), (99, 8, 3, 16, 32), (4, 8, 3, 16, 48), (99, 4, 4, 12, 32),
                           (4, 8, 3, 24, 48), (99, 8, 4, 16, 48)):
    F["halving"][f"sh3 top{k1} {n1}>top{k2} {n2}>top2 {n3}"] = sim.sh3(k1, n1, k2, n2, n3)

# two-sided sequential stop on the top two (race with k = 2), and elimination races on wider menus
F["seq"] = {}
for looks in ((8, 16, 32), (8, 16, 24, 32), (16, 32), (8, 32), (8, 16, 32, 64), (16, 32, 64), (16, 32, 48, 64), (8, 16, 32, 48, 64)):
    for z in (1.5, 2.0, 2.5, 3.0):
        F["seq"]["seq2 " + "/".join(map(str, looks)) + f" z{z}"] = sim.race(2, looks, z)
F["race"] = {}
for k in (3, 4, 99):
    for looks in ((8, 16, 32), (8, 16, 24, 32), (16, 32), (8, 16, 32, 64), (16, 32, 64)):
        for z in (1.0, 1.5, 2.0, 2.5):
            F["race"][f"race top{k} " + "/".join(map(str, looks)) + f" z{z}"] = sim.race(k, looks, z)
    for looks in ((8, 16, 32), (8, 16, 32, 64)):
        for z in (1.5, 2.0):
            F["race"][f"race top{k} p>=0.02 " + "/".join(map(str, looks)) + f" z{z}"] = sim.race(k, looks, z, pmin=0.02)

# no search when the proposer is sure
F["skip"] = {f"skip p1>={th} else tuned": sim.skip(th, sim.fanbudget(sim.TUNED)) for th in (0.9, 0.95, 0.98, 0.99, 0.995, 0.999)}

# how the two are compared
F["est"] = {f"top2x{n} {kd}": sim.est(n, kd) for n in (16, 32) for kd in ("logpair", "log", "median", "trim", "sign", "winsor-diff")}
F["shrink"] = {f"top2x{n} shrink g{g} t{t}": sim.shrink(n, g, t) for n in (8, 16, 32) for g in (0.0, 0.01, 0.02, 0.05)
               for t in (0.02, 0.05, 0.1, 0.2)}
F["shrink"].update({f"top3x{n} shrink g{g} t{t}": sim.shrink(n, g, t, k=3) for n in (16, 24) for g in (0.01, 0.02) for t in (0.05, 0.1)})

# worlds by game phase (top two)
F["phase"] = {
    "phase 7+:48 3+:32 else 16": sim.phased([(7, 48), (3, 32), (-99, 16)]),
    "phase 7+:64 3+:32 else 16": sim.phased([(7, 64), (3, 32), (-99, 16)]),
    "phase 7+:32 3+:32 else 16": sim.phased([(7, 32), (3, 32), (-99, 16)]),
    "phase 7+:32 3+:32 else 8": sim.phased([(7, 32), (3, 32), (-99, 8)]),
    "phase 7+:24 3+:32 else 32": sim.phased([(7, 24), (3, 32), (-99, 32)]),
    "phase 7+:16 3+:32 else 48": sim.phased([(7, 16), (3, 32), (-99, 48)]),
    "phase 7+:24 3+:40 else 64": sim.phased([(7, 24), (3, 40), (-99, 64)]),
    "phase 7+:16 3+:48 else 64": sim.phased([(7, 16), (3, 48), (-99, 64)]),
    "phase 10+:16 7+:24 3+:48 else 64": sim.phased([(10, 16), (7, 24), (3, 48), (-99, 64)]),
    "phase 7+:48 3+:24 else 8": sim.phased([(7, 48), (3, 24), (-99, 8)]),
}

rules = dict(F["ref"])
for fam, d in F.items():
    if fam != "ref" and (not want or fam in want):
        rules.update(d)
t = time.time()
rows, names, wa, val, types = sim.run(rules, reps=reps, types_ref="tuned")
print(f"{len(rows)} states, {len(names)} rules, {reps} repetitions, {time.time()-t:.0f} s")
tag = "-".join(sorted(want)) if want else "all"
np.savez_compressed(sim.REPO / f"out/frontier/run2-{tag}.npz", names=np.array(names), wa=wa, val=val)
json.dump({n: t for n, t in zip(names, types)}, open(sim.REPO / f"out/frontier/run2-{tag}-types.json", "w"))
tab = sim.table(rows, names, wa, val, ref="tuned")
tab.sort(key=lambda t: t["cpu_x"])
sim.show(tab, "all states; reference = the tuned setting's emulation; sorted by CPU")
