"""order_share.py: in states whose pile has at most five cards (every order stored on many deck seeds), the share of
the top-two difference's variance over worlds that the pile's order explains. Sampling every order equally often
removes that share; FanBudget draws orders at random (and a pair shares its order when the pile has at most five)."""
import collections
import pickle
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sim

bank = pickle.load(open(sim.REPO / "out/frontier/bank.pkl", "rb"))
rows = [r for r in bank if r["arm"] in "BD" and r["all_moves"] and len(r["moves"]) >= 2]
by = collections.defaultdict(list)
n_all = len(rows)
for r in rows:
    if r["mode"] == "fan":
        continue
    K = int(r["orders"]); R = r["n"] // K
    x = r["x"].astype(float)
    m = max(x[:2].mean(), 1.0)
    g = ((x[0] - x[1]) / m).reshape(R, K)                 # world = rep * K + order
    within = g.var(axis=0, ddof=1).mean() if R > 1 else 0.0
    between = max(g.mean(axis=0).var(ddof=1) - within / R, 0.0) if K > 1 else 0.0
    by[r["pile"]].append((between, within, K, R))
print("pile: states (share of all) | orders | deck seeds an order | sd of the difference over worlds | share explained by the order | worlds saved by sampling every order equally")
tb = tw = 0.0
for pile in sorted(by):
    a = np.array(by[pile])
    b, w = a[:, 0].mean(), a[:, 1].mean()
    tb += a[:, 0].sum(); tw += a[:, 1].sum()
    share = b / (b + w) if b + w > 0 else 0.0
    print(f"  {pile:2d}: {len(a):5d} ({len(a) / n_all:.3f}) | {a[:, 2].mean():6.1f} | {a[:, 3].mean():5.1f} | {100 * np.sqrt(b + w):6.2f} % | {share:.3f} | {share:.0%}")
print(f"  all piles of at most five: share explained by the order {tb / (tb + tw):.3f}; states {sum(len(v) for v in by.values()) / n_all:.3f} of all")
