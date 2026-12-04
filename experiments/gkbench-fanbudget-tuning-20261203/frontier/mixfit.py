"""mixfit.py: a two-scale prior for a candidate's true advantage around gamma * (logit difference) (+ an offset for
a drink offered against a card), fitted by maximum likelihood on the bank's full-precision advantages, with their
own sampling error. Fitted on all questions and on two halves of the questions (for cross-fitted evaluation)."""
import json
import math
import sys

import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import sim


def records(rows):
    out = []
    for r in rows:
        x = r["x"].astype(float)
        scale = x[:2].mean()
        p = r["probs"]
        n = x.shape[1]
        for m in range(1, min(4, x.shape[0])):
            d = (x[m] - x[0]) / scale
            out.append((d.mean(), d.var(ddof=1) / n, math.log(max(p[m], 1e-30)) - math.log(max(p[0], 1e-30)),
                        1.0 if (r["moves"][0][0] == "play" and r["moves"][m][0] == "drink") else 0.0))
    return np.array(out)


def nll(par, R):
    g, off, w, t1, t2 = par
    res = R[:, 0] - g * R[:, 2] - off * R[:, 3]
    v1 = t1 * t1 + R[:, 1]; v2 = t2 * t2 + R[:, 1]
    l1 = w * np.exp(-0.5 * res * res / v1) / np.sqrt(v1); l2 = (1 - w) * np.exp(-0.5 * res * res / v2) / np.sqrt(v2)
    return -np.log(l1 + l2 + 1e-300).sum()


def fit(R):
    best = None
    # coordinate search from a coarse grid (5 parameters; no optimiser in this environment)
    par = np.array([0.03, -0.015, 0.7, 0.03, 0.15])
    step = np.array([0.01, 0.01, 0.1, 0.01, 0.05])
    cur = nll(par, R)
    for it in range(200):
        moved = False
        for i in range(5):
            for s in (+1, -1):
                q = par.copy(); q[i] += s * step[i]
                if not (0.02 < q[2] < 0.98 and q[3] > 0.002 and q[4] > q[3]):
                    continue
                v = nll(q, R)
                if v < cur - 1e-9:
                    par, cur, moved = q, v, True
        if not moved:
            step /= 2
            if step.max() < 1e-4:
                break
    return par, cur


rows, _ = sim.load("BD")
qs = sorted({r["q"] for r in rows})
rng = np.random.default_rng(20261204)
perm = rng.permutation(len(qs))
half = {qs[i]: (0 if k < len(qs) // 2 else 1) for k, i in enumerate(perm)}
out = {}
for label, sel in (("all", lambda r: True), ("half0", lambda r: half[r["q"]] == 0), ("half1", lambda r: half[r["q"]] == 1)):
    R = records([r for r in rows if sel(r)])
    par, v = fit(R)
    # the one-scale fit for comparison
    one = min(((nll(np.array([g, o, 0.5, t, t + 1e-6]), R), g, o, t) for g in (0.025, 0.03, 0.035) for o in (0, -0.01, -0.02)
               for t in (0.04, 0.06, 0.08, 0.10, 0.12)), key=lambda z: z[0])
    out[label] = dict(gamma=par[0], drink_offset=par[1], w=par[2], tau1=par[3], tau2=par[4], n=len(R))
    print(f"{label:6s} n {len(R):5d}: gamma {par[0]:.4f}, drink offset {par[1]:+.4f}, weight {par[2]:.3f} on tau {par[3]:.4f}, else tau {par[4]:.4f};"
          f" nll {v:.1f} (one scale: {one[0]:.1f} at gamma {one[1]}, offset {one[2]}, tau {one[3]})")
out["half_of_question"] = half
json.dump(out, open(sim.REPO / "out/frontier/mixfit.json", "w"), indent=1)
