"""variance_parts.py: where the noise of the top-two comparison comes from, in the bank's stored worlds.

Fan states (64 pairs; a pair shares the first four cards of the pile, tails reversed): the spread of the difference
between the proposer's first two moves, over single worlds and over pair means. Enumerated states (pile of at most
five cards; every order of the pile on several deck seeds): the share of the difference's variance that the pile's
order explains. Also how often a decision follows another one in the same turn."""
import collections
import pickle
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sim

bank = pickle.load(open(sim.REPO / "out/frontier/bank.pkl", "rb"))
rows = [r for r in bank if r["arm"] in "BD" and r["all_moves"] and len(r["moves"]) >= 2]
band = lambda tl: "1-2" if tl <= 2 else "3-4" if tl <= 4 else "5-8" if tl <= 8 else "9+"    # noqa: E731
fan = collections.defaultdict(list)
enum = collections.defaultdict(list)
for r in rows:
    x = r["x"].astype(float)
    m = max(x[:2].mean(), 1.0)
    d = (x[0] - x[1]) / m
    if d.var() == 0:
        continue
    if r["mode"] == "fan":
        P = r["n"] // 2
        dp = d.reshape(P, 2)
        vw = d.var(ddof=1)                               # single worlds
        vpm = dp.mean(axis=1).var(ddof=1)                # pair means
        w = (dp[:, 0] - dp[:, 1]).var(ddof=1)            # within-pair difference
        s = (x[0] / m).reshape(P, 2)
        fan[band(r["turns_left"])].append((vw, vpm, w, s.var(ddof=1), s.mean(axis=1).var(ddof=1)))
        fan["all"].append(fan[band(r["turns_left"])][-1])
    else:
        K = int(r["orders"]); R = r["n"] // K
        g = d.reshape(R, K)                               # world = rep * K + order
        tot = g.var(ddof=1)
        within = g.var(axis=0, ddof=1).mean()             # over deck seeds, one order
        between = max(g.mean(axis=0).var(ddof=1) - within / R, 0.0)
        enum[band(r["turns_left"])].append((tot, between, within, K, R))
        enum["all"].append(enum[band(r["turns_left"])][-1])
print("fan states: variance of the top-two difference (shares of the squared mean score), pooled over states")
print("  turns left: states | sd of a world | sd of a pair mean | pair-mean variance over half the world variance (1 = independent worlds, 2 = identical) | within-pair correlation | the same for one move's score")
for b in ("9+", "5-8", "3-4", "1-2", "all"):
    a = np.array(fan[b])
    if not len(a):
        continue
    vw, vpm, w, sw, spm = a.mean(axis=0)
    rho = 2 * vpm / vw - 1
    rho_s = 2 * spm / sw - 1
    print(f"  {b:4s} {len(a):5d} | {100*np.sqrt(vw):6.2f} % | {100*np.sqrt(vpm):6.2f} % | {2*vpm/vw:5.2f} | {rho:+.3f} | {rho_s:+.3f}")
print("enumerated states (pile of at most five cards): share of the difference's variance explained by the pile's order")
for b in ("9+", "5-8", "3-4", "1-2", "all"):
    a = np.array(enum[b])
    if not len(a):
        continue
    tot, between, within = a[:, 0].mean(), a[:, 1].mean(), a[:, 2].mean()
    print(f"  {b:4s} {len(a):5d} | sd of a world {100*np.sqrt(tot):6.2f} % | order {between/(between+within):.3f} | deck seed and search {within/(between+within):.3f} | orders {a[:,3].mean():.1f}, seeds an order {a[:,4].mean():.1f}")
print(f"share of states by mode: fan {sum(1 for r in rows if r['mode']=='fan')/len(rows):.3f}, enumerated {sum(1 for r in rows if r['mode']!='fan')/len(rows):.3f}")

# decisions that follow another in the same turn (every stored decision of arms B and D)
allr = [r for r in bank if r["arm"] in "BD"]
games = collections.defaultdict(list)
for r in allr:
    games[(r["arm"], r["panel"], r["q"], r["deal"])].append(r)
same = tot = 0
kinds = collections.Counter()
for g in games.values():
    g.sort(key=lambda r: r["step"])
    for a, b in zip(g, g[1:]):
        tot += 1
        if a["turns_left"] == b["turns_left"]:
            same += 1
print(f"stored decisions {len(allr)} in {len(games)} games; a decision whose previous stored decision is in the same turn: {same/tot:.3f}")
print("keys of a state:", sorted(k for k in allr[0] if k != "x"))
