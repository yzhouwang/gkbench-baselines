"""run1.py: calibration. FanBudget emulations (control, the tuned setting, the world-count arms of the screen) and
fixed top-k x n rules, judged on held-out worlds."""
import sys
import time

import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import sim

rules = {
    "top1": sim.r_top1,
    "control": sim.fanbudget(sim.DEFAULTS),
    "ord-8": sim.fanbudget(sim.ORD8),
    "ord-12": sim.fanbudget(sim.ORD12),
    "ord-20": sim.fanbudget(dict(sim.DEFAULTS, ord_worlds=20, income=40)),
    "ord-32": sim.fanbudget(sim.ORD32),
    "low-seq-z2": sim.fanbudget(dict(sim.DEFAULTS, low_rule="seq")),
    "tuned": sim.fanbudget(sim.TUNED),
}
for k in (2, 3, 4, 5, 99):
    for n in (2, 4, 8, 12, 16, 24, 32, 48, 64):
        rules[f"top{k}x{n}"] = sim.fix(k, n)
t = time.time()
rows, names, wa, val, _types = sim.run(rules, reps=int(sys.argv[1]) if len(sys.argv) > 1 else 8)
print(f"{len(rows)} states, {time.time()-t:.0f} s")
np.savez_compressed(sim.REPO / "out/frontier/run1.npz", names=np.array(names), wa=wa, val=val)
sim.show(sim.table(rows, names, wa, val, ref="control"), "all states; reference = the control emulation")
