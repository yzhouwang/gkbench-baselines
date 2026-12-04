"""prior_fit.py: what the proposer's probabilities say about a candidate's true advantage. For the proposer's second,
third and fourth move: the advantage over its first move at full precision (all stored worlds, % of the mean score)
against the difference of log probabilities; by move kind as well."""
import collections
import math
import sys

import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import sim

rows, _ = sim.load("BD")
recs = []
for r in rows:
    x = r["x"].astype(float)
    mu = x.mean(axis=1)
    scale = mu[:2].mean()
    p = r["probs"]
    n = x.shape[1]
    for m in range(1, min(4, len(mu))):
        d = (x[m] - x[0]) / scale
        recs.append(dict(m=m, theta=100 * d.mean(), se=100 * d.std(ddof=1) / math.sqrt(n), sd=100 * d.std(ddof=1),
                         l=math.log(max(p[m], 1e-30)) - math.log(max(p[0], 1e-30)), k0=r["moves"][0][0], km=r["moves"][m][0],
                         set=r["set"], q=r["q"], tl=r["turns_left"]))
R = recs
print("candidate rank; logit-difference bin: n, mean true advantage %, sd of the true advantage %, share with advantage > 0, per-world sd % (mean)")
for m in (1, 2, 3):
    rs = [x for x in R if x["m"] == m]
    for lo, hi in ((-0.5, 0.01), (-1, -0.5), (-2, -1), (-3, -2), (-5, -3), (-8, -5), (-99, -8)):
        b = [x for x in rs if lo < x["l"] <= hi]
        if len(b) < 20:
            continue
        th = np.array([x["theta"] for x in b]); se = np.array([x["se"] for x in b])
        # sd of the true advantage: observed variance minus the mean sampling variance of the full-precision mean
        v = max(th.var(ddof=1) - np.mean(se**2), 0)
        print(f"  rank {m+1}  l in ({lo:5.1f}, {hi:5.2f}]  n {len(b):5d}  mean {th.mean():+7.2f}  sd {math.sqrt(v):6.2f}  median {np.median(th):+6.2f}  >0: {np.mean(th > 0):.3f}  world sd {np.mean([x['sd'] for x in b]):5.1f}")
# linear fit theta = a + g * l, by rank, and pooled; then by kind pair for rank 2
def fit(rs, label):
    l = np.array([x["l"] for x in rs]); th = np.array([x["theta"] for x in rs]); se = np.array([x["se"] for x in rs])
    A = np.stack([np.ones_like(l), l], axis=1)
    coef, *_ = np.linalg.lstsq(A, th, rcond=None)
    res = th - A @ coef
    tau2 = max(res.var(ddof=2) - np.mean(se**2), 0)
    g0 = (l * th).sum() / (l * l).sum()                                   # through the origin
    res0 = th - g0 * l
    tau0 = max(res0.var(ddof=1) - np.mean(se**2), 0)
    # robust scale of the residual (the distribution is heavy-tailed): 1.4826 * MAD
    mad = 1.4826 * np.median(np.abs(res0 - np.median(res0)))
    print(f"  {label:34s} n {len(rs):5d}: theta = {coef[0]:+.2f} + {coef[1]:.3f} l, tau {math.sqrt(tau2):.2f} | through 0: gamma {g0:.3f} (as a share: {g0/100:.4f}), tau {math.sqrt(tau0):.2f}, robust tau {mad:.2f}")
print("\nlinear fits (advantage in % of the score)")
for m in (1, 2, 3):
    fit([x for x in R if x["m"] == m], f"rank {m+1}")
fit(R, "ranks 2-4 pooled")
for s in ("hif", "idolroad", "nia"):
    fit([x for x in R if x["set"] == s], f"ranks 2-4, {s}")
print("\nby kind (first move > candidate), ranks 2-4 pooled: n, mean advantage %, mean of gamma*l with the pooled gamma, residual mean %")
g = (np.array([x["l"] for x in R]) * np.array([x["theta"] for x in R])).sum() / (np.array([x["l"] for x in R]) ** 2).sum()
kinds = collections.defaultdict(list)
for x in R:
    kinds[x["k0"] + ">" + x["km"]].append(x)
for k, rs in sorted(kinds.items(), key=lambda kv: -len(kv[1])):
    th = np.array([x["theta"] for x in rs]); l = np.array([x["l"] for x in rs])
    res = th - g * l
    print(f"  {k:12s} n {len(rs):5d}  mean {th.mean():+7.2f}  prior mean {np.mean(g*l):+7.2f}  residual {res.mean():+6.2f} (se {res.std(ddof=1)/math.sqrt(len(rs)):.2f})  share > 0: {np.mean(th > 0):.3f}")
