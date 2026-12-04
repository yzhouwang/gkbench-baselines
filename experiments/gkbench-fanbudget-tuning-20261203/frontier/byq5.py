"""byq5.py: the cross-fitted rules of run5 by collection, by question and by number of legal moves."""
import collections
import sys

import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import sim

z = np.load(sim.REPO / "out/frontier/run5.npz", allow_pickle=True)
names = list(z["names"]); wa = z["wa"]; val = z["val"]
rows, _ = sim.load("BD")
j0 = names.index("tuned")
cost = np.array([r["c"] for r in rows])
g = lambda nm: 100 * (val[names.index(nm)] / val[j0] - 1)                 # noqa: E731
cpu = lambda nm, idx=None: float((wa[names.index(nm)] * cost)[idx].sum() / (wa[j0] * cost)[idx].sum()) if idx is not None else float((wa[names.index(nm)] * cost).sum() / (wa[j0] * cost).sum())   # noqa: E731
pick = sys.argv[1:] or ["control", "S+mpost top3x16", "S+mpost top3x20", "S+mrace top3 8/16 z1.0", "S+mrace top3 8/16/24 z1.0",
                        "S+mrace top3 16/32 z1.0", "S+mrace top4 8/16/24/32 z1.0", "S+mrace top4 16/32 z1.0",
                        "S+mrace top3 16/32/48 z1.0", "S+top2x64"]
pick = [p for p in pick if p in names]
sets = sorted({r["set"] for r in rows})
byq = collections.defaultdict(list)
for i, r in enumerate(rows):
    byq[(r["set"], r["q"])].append(i)
print("rule: CPU x tuned | pooled gain | " + " | ".join(sets) + " | median question, share of questions > 0 | without the 3 largest questions | 2-3 / 4-5 / 6+ legal moves")
for nm in pick:
    G = g(nm)
    per = []
    for s in sets:
        idx = np.array([i for i, r in enumerate(rows) if r["set"] == s])
        per.append(f"{G[idx].mean():+.3f} ({cpu(nm, idx):.2f})")
    q = np.array([G[np.array(i)].mean() for i in byq.values()])
    order = sorted(byq.items(), key=lambda kv: -G[kv[1]].sum())
    keep = np.array([i for kv in order[3:] for i in kv[1]])
    lm = []
    for lo, hi in ((2, 3), (4, 5), (6, 99)):
        idx = np.array([i for i, r in enumerate(rows) if lo <= len(r["moves"]) <= hi])
        lm.append(f"{G[idx].mean():+.3f}")
    print(f"  {nm:32s} {cpu(nm):.2f} | {G.mean():+.3f} | " + " | ".join(per) + f" | {np.median(q):+.3f}, {np.mean(q > 0):.2f} | {G[keep].mean():+.3f} | " + " / ".join(lm))
