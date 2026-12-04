"""cache_stats.py: FanBudget's real search calls (the Mac's cache, default search), to check the bank's noise model:
how decisive a call is (z of the pair differences), how often half of its worlds would have chosen otherwise, and
how often the third candidate of a rich call wins."""
import collections
import datetime
import pickle
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sim

REPO = Path(__file__).resolve().parents[1]
calls = pickle.load(open(REPO / "out/frontier/cache.pkl", "rb"))
t0 = datetime.datetime(2026, 12, 4, 3, 59, tzinfo=datetime.timezone(datetime.timedelta(hours=8))).timestamp()
late = [c for c in calls if c["at"] >= t0]


def zstat(a, b):
    d = (a - b).reshape(-1, 2).sum(axis=1).astype(float)
    s = d.std(ddof=1)
    return d.mean() / (s / np.sqrt(len(d))) if s > 0 else (np.inf if d.mean() > 0 else -np.inf if d.mean() < 0 else 0.0)


def describe(zs, flips, rel, sd, label):
    zs = np.array(zs); a = np.abs(zs)
    print(f"{label}: n {len(zs)}; |z| < 1: {np.mean(a < 1):.3f}, 1-2: {np.mean((a >= 1) & (a < 2)):.3f}, 2-3: {np.mean((a >= 2) & (a < 3)):.3f}, "
          f">= 3: {np.mean(a >= 3):.3f}; second beats first: {np.mean(zs < 0):.3f}; first half of the worlds picks otherwise: {np.mean(flips):.3f}; "
          f"|mean diff| median {100*np.median(rel):.2f} %; sd of a world's diff median {100*np.median(sd):.1f} % mean {100*np.mean(sd):.1f} %")


for w in (16, 32):
    zs, flips, rel, sd = [], [], [], []
    for c in late:
        x = c["x"]
        if x.shape != (2, w):
            continue
        a, b = x[0].astype(float), x[1].astype(float)
        zs.append(zstat(a, b))
        h = w // 2
        flips.append((a[:h].sum() >= b[:h].sum()) != (a.sum() >= b.sum()))
        m = (a.mean() + b.mean()) / 2
        rel.append(abs(a.mean() - b.mean()) / max(m, 1)); sd.append((a - b).std(ddof=1) / max(m, 1))
    describe(zs, flips, rel, sd, f"cache, real calls, 2 x {w}")

# the same statistics in the bank's emulation (ordinary-path states: neff >= 1.25), one draw a state
rows, games = sim.load("BD")
rng = np.random.default_rng(5)
for w in (16, 32):
    zs, flips, rel, sd = [], [], [], []
    for r in rows:
        if r["neff"] < 1.25:
            continue
        d = sim.Draw(r, rng)
        a, b = d.vals(0, 0, w), d.vals(1, 0, w)
        zs.append(zstat(a, b))
        h = w // 2
        flips.append((a[:h].sum() >= b[:h].sum()) != (a.sum() >= b.sum()))
        m = (a.mean() + b.mean()) / 2
        rel.append(abs(a.mean() - b.mean()) / max(m, 1)); sd.append((a - b).std(ddof=1) / max(m, 1))
    describe(zs, flips, rel, sd, f"bank emulation, 2 x {w} (neff >= 1.25)")

# rich calls: does the third candidate win, by plain sums?
for w in (24, 32, 48, 64):
    win = collections.Counter(); marg = []
    for c in late:
        x = c["x"]
        if x.shape != (3, w):
            continue
        s = x.sum(axis=1).astype(float)
        k = int(np.argmax(s)); win[k] += 1
        if k == 2:
            marg.append((s[2] - max(s[0], s[1])) / s.mean())
    n = sum(win.values())
    if n:
        print(f"cache, rich calls 3 x {w}: n {n}; best by sum: first {win[0]/n:.3f}, second {win[1]/n:.3f}, third {win[2]/n:.3f}; "
              f"third's margin when it wins: mean {100*np.mean(marg):.2f} % median {100*np.median(marg):.2f} %")
for w in (24, 32):
    win = collections.Counter(); marg = []
    for r in rows:
        if r["neff"] <= 2.5 or len(r["moves"]) < 3:
            continue
        d = sim.Draw(r, rng)
        s = np.array([d.vals(m, 0, w).sum() for m in range(3)])
        k = int(np.argmax(s)); win[k] += 1
        if k == 2:
            marg.append((s[2] - max(s[0], s[1])) / s.mean())
    n = sum(win.values())
    print(f"bank emulation, 3 x {w} at neff > 2.5: n {n}; best by sum: first {win[0]/n:.3f}, second {win[1]/n:.3f}, third {win[2]/n:.3f}; "
          f"third's margin when it wins: mean {100*np.mean(marg):.2f} % median {100*np.median(marg):.2f} %")
