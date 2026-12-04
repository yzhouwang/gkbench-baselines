"""describe.py: first look at the bank (no rule simulated): where the 128-world best move sits in UINet's ranking,
what the menu is worth at full precision, noise of the paired difference, pile sizes, CPU by game phase."""
import collections
import pickle
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
bank = pickle.load(open(REPO / "out/frontier/bank.pkl", "rb"))
full = [r for r in bank if r["all_moves"] and r["arm"] in "BD" and len(r["moves"]) >= 2]
print(len(bank), "decisions;", len(full), "with every legal move (arms B, D)")
print("collections:", dict(collections.Counter(r["set"] for r in full)))
print("legal moves:", sorted(collections.Counter(len(r["moves"]) for r in full).items()))
print("pile:", sorted(collections.Counter(min(r["pile"], 12) for r in full).items()))
print("turns_left:", sorted(collections.Counter(r["turns_left"] for r in full).items()))

# --- rank of the full-precision best move, and value of a top-k menu chosen at full precision
rank_best = collections.Counter()
val = collections.defaultdict(list)
for r in full:
    mu = r["x"].mean(axis=1)
    b = int(np.argmax(mu))
    rank_best[min(b, 5)] += 1
    for k in (1, 2, 3, 4, 99):
        val[k].append(mu[:k].max() / mu.max())
print("rank of the best-by-all-worlds move in UINet's order (0 = top-1; 5 = sixth or later):",
      {k: round(v / len(full), 4) for k, v in sorted(rank_best.items())})
for k in (1, 2, 3, 4):
    v = np.array(val[k])
    print(f"menu top-{k}, chosen at full precision: mean shortfall to the best move {100 * (1 - v.mean()):.3f} % a decision;"
          f" share of decisions with a shortfall {np.mean(v < 1):.3f}")

# --- noise: per-world sd of one move, of the difference between UINet's top two, correlation, pair structure
rows = []
for r in full:
    x = r["x"].astype(float)
    m = x.mean()
    a, b = x[0], x[1]
    d = a - b
    row = dict(mode=r["mode"], tl=r["turns_left"], pile=r["pile"], neff=r["neff"], m=m, sd_a=a.std(ddof=1) / m,
               sd_d=d.std(ddof=1) / m, gap=abs(d.mean()) / m,
               corr=float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else np.nan)
    if r["mode"] == "fan":
        pm = d.reshape(-1, 2).mean(axis=1)            # pair means: worlds 2i, 2i+1 share the next four draws
        within = (d.reshape(-1, 2)[:, 0] - d.reshape(-1, 2)[:, 1])
        row.update(var_pairmean=pm.var(ddof=1) / m**2, var_within=(within**2).mean() / 2 / m**2)
    rows.append(row)


def summ(sel, label):
    rs = [x for x in rows if sel(x)]
    if not rs:
        return
    g = lambda k: np.nanmean([x[k] for x in rs])                       # noqa: E731
    med = lambda k: np.nanmedian([x[k] for x in rs])                   # noqa: E731
    s = f"{label:28s} n={len(rs):5d} sd(one move) {100*g('sd_a'):5.1f} %  sd(diff top-2) {100*g('sd_d'):5.1f} % (median {100*med('sd_d'):4.1f})"
    s += f"  |gap| mean {100*g('gap'):5.2f} % median {100*med('gap'):5.2f} %  corr {g('corr'):.2f}"
    fan = [x for x in rs if "var_pairmean" in x]
    if fan:
        vw = np.mean([x["var_within"] for x in fan]); vp = np.mean([x["var_pairmean"] for x in fan])
        # var(pair mean) = var_between + var_within/2
        vb = vp - vw / 2
        s += f"  fan: var between hands {1e4*vb:6.2f}, within a hand {1e4*vw:6.2f} (%^2), share between {vb/(vb+vw):.2f}"
    print(s)


summ(lambda x: True, "all")
summ(lambda x: x["mode"] == "fan", "fan (pile > 5)")
summ(lambda x: x["mode"] == "enumerated", "enumerated (pile <= 5)")
for lo, hi in ((1, 2), (3, 4), (5, 6), (7, 9), (10, 99)):
    summ(lambda x: lo <= x["tl"] <= hi, f"turns left {lo}-{hi}")
for lo, hi in ((1, 1.25), (1.25, 2.5), (2.5, 99)):
    summ(lambda x: lo <= x["neff"] < hi, f"neff {lo}-{hi}")

# --- CPU a world-action by phase (oracle, standard tier), and FanBudget's own shadow CPU
c = collections.defaultdict(list); ca = collections.defaultdict(list)
for r in full:
    if r["tier"] == "standard" and r["oracle_cpu"]:
        c[min(r["turns_left"], 12)].append(r["oracle_cpu"] / (r["n"] * len(r["moves"])))
    if r["a_cpu"]:
        ca[min(r["turns_left"], 12)].append(r["a_cpu"])
print("turns_left: oracle CPU ms a world-action (mean) | FanBudget shadow CPU s a decision (mean) | decisions")
for t in sorted(c):
    print(f"  {t:2d}: {1e3*np.mean(c[t]):7.2f} | {np.mean(ca.get(t, [np.nan])):6.3f} | {len(c[t])}")
