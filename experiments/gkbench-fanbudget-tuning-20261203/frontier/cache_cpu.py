"""cache_cpu.py: what a call of the fan search costs, from the Mac's cache. Calls stored after S2 began (12-04 03:59
HKT) all use the default search (10,000 transitions, pairs, prefix 4): the cost by world count is read there."""
import collections
import datetime
import pickle
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
calls = pickle.load(open(REPO / "out/frontier/cache.pkl", "rb"))
t0 = datetime.datetime(2026, 12, 4, 3, 59, tzinfo=datetime.timezone(datetime.timedelta(hours=8))).timestamp()
late = [c for c in calls if c["at"] >= t0]
print(len(calls), "calls;", len(late), "after S2 began; hosts", collections.Counter(c["host"] for c in late).most_common(4))
g = collections.defaultdict(list)
for c in late:
    w = c["x"].shape[1]
    g[(len(c["moves"]), w)].append(c)
print(f"{'roots':>5s} {'worlds':>6s} {'calls':>7s} {'cpu s':>7s} {'ms/wa':>7s} {'searches/wa':>11s} {'ms/search':>9s} {'conflicts':>9s} {'shared':>7s} {'depth':>5s}")
for (k, w), cs in sorted(g.items()):
    cpu = np.array([c["cpu"] for c in cs])
    ns = np.array([c["stats"].get("native_searches", np.nan) for c in cs], float)
    cf = np.array([c["stats"].get("conflicting_decisions", np.nan) for c in cs], float)
    sh = np.array([c["stats"].get("shared_decisions", np.nan) for c in cs], float)
    dp = np.array([c["stats"].get("max_shared_depth", np.nan) for c in cs], float)
    print(f"{k:5d} {w:6d} {len(cs):7d} {cpu.mean():7.3f} {1e3*cpu.sum()/(k*w*len(cs)):7.2f} {ns.sum()/(k*w*len(cs)):11.2f} "
          f"{1e3*cpu.sum()/ns.sum():9.2f} {np.nanmean(cf):9.2f} {np.nanmean(sh):7.2f} {np.nanmean(dp):5.2f}")
# share of CPU by call shape
tot = sum(c["cpu"] for c in late)
print("CPU share by (roots, worlds):", {k: round(sum(c["cpu"] for c in v) / tot, 3) for k, v in sorted(g.items())})
# distribution of searches per world-action for the two main shapes
for key in ((2, 16), (2, 32)):
    r = np.array([c["stats"]["native_searches"] / (key[0] * key[1]) for c in g[key]])
    print(key, "searches a world-action: quantiles 10/50/90/99", np.round(np.quantile(r, [.1, .5, .9, .99]), 2),
          "share of calls with no repair", round(float(np.mean(r <= 1.0)), 3))
