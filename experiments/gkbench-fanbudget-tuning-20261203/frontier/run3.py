"""run3.py: the screen's own settings in the emulation, against the control, next to what the screen measured in
whole games: the calibration of a judged gain a decision against a game's gain."""
import sys

import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import sim

D = sim.DEFAULTS
S = {
    "control": {},
    "low-gate-1.5": dict(low_gate=1.5), "low-gate-2.0": dict(low_gate=2.0),
    "low-margin-0.01": dict(low_margin=0.01), "low-margin-0.05": dict(low_margin=0.05),
    "low-seq-z2": dict(low_rule="seq"),
    "rich-gate-2.0": dict(rich_gate=2.0), "rich-16": dict(rich_lo=16, rich_hi=16),
    "ord-12": dict(ord_worlds=12), "ord-20": dict(ord_worlds=20, income=40),
    "ord-8": dict(ord_worlds=8, income=16, low_block=2, low_rest=4, rich_lo=12, rich_hi=16),
    "ord-32": dict(ord_worlds=32, income=64, low_block=8, low_rest=16, rich_lo=48, rich_hi=64),
    "income-40": dict(income=40),
    "tuned": dict(low_rule="seq", ord_worlds=32, income=64, low_block=8, low_rest=16, rich_lo=48, rich_hi=64),
}
REAL = {  # S1, gain % over the control [95 %], 1,280 deals; tuned: C1, 4,185 deals; ord-32: also 2,560 deals
    "low-gate-1.5": (-0.25, -0.95, 0.42), "low-gate-2.0": (-1.56, -3.28, 0.12), "low-margin-0.01": (-0.04, -0.17, 0.01),
    "low-margin-0.05": (-0.05, -0.13, 0.01), "low-seq-z2": (0.14, -0.27, 0.62), "rich-gate-2.0": (0.03, -0.15, 0.26),
    "rich-16": (-0.10, -0.69, 0.47), "ord-12": (-2.60, -4.78, -0.33), "ord-20": (-0.98, -2.79, 0.85),
    "ord-8": (-4.89, -7.25, -2.59), "ord-32": (0.06, -2.20, 2.26), "income-40": (0.00, -1.72, 1.70),
    "tuned": (2.50, 1.01, 4.09),
}
rules = {k: sim.fanbudget(dict(D, **v)) for k, v in S.items()}
# the same settings with the rich path compared by plain sums instead of the shrunk log rule
for k in ("rich-16", "income-40"):
    rules[k + " (sum)"] = sim.fanbudget(dict(D, **S[k]), rich_sum=True)
reps = int(sys.argv[1]) if len(sys.argv) > 1 else 16
rows, names, wa, val, types = sim.run(rules, reps=reps, types_ref="control")
tab = sim.table(rows, names, wa, val, ref="control")
print(f"{'setting':22s} {'wa x':>5s} {'CPU x':>5s} {'judged gain %/decision [95 %]':>32s} {'changed':>8s}   whole games % [95 %]")
n = len(rows)
for t in tab:
    ty = types[names.index(t["rule"])]
    changed = sum(v[1] for v in ty.values()) / n
    real = REAL.get(t["rule"])
    print(f"{t['rule']:22s} {t['wa_x']:5.2f} {t['cpu_x']:5.2f}   {t['gain']:+8.3f} [{t['lo']:+.3f}, {t['hi']:+.3f}] {changed:8.3f}   "
          + (f"{real[0]:+.2f} [{real[1]:+.2f}, {real[2]:+.2f}]" if real else ""))
