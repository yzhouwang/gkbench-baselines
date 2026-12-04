"""seed_noise.py: how much of a world's score is the search's own luck. The kernel study timed the current kernel
on 515 of FanBudget's own states with three search seeds a budget (read-only here): the spread of the score over
seeds, for one state and one world, is search noise alone. Compared with the spread over worlds in the bank."""
import collections
import glob
import json
import sys
from pathlib import Path

import numpy as np

K = Path("<kernel study's stored control games>")
by = collections.defaultdict(lambda: collections.defaultdict(list))     # budget -> turns band -> (cv2, mean)
allb = collections.defaultdict(list)
for f in sorted(glob.glob(str(K / "*.json"))):
    j = json.load(open(f))
    tl = j["meta"]["turns_left"]
    band = "1-2" if tl <= 2 else "3-4" if tl <= 4 else "5-8" if tl <= 8 else "9+"
    sc = collections.defaultdict(list)
    for r in j["rows"]:
        if r["arm"] == "A" and r["status"] == 0:
            sc[r["budget"]].append(r["score"])
    for b, v in sc.items():
        if len(v) == 3 and np.mean(v) > 0:
            cv2 = np.var(v, ddof=1) / np.mean(v) ** 2
            by[b][band].append(cv2)
            allb[b].append(cv2)
print("search-seed noise of one call of the current kernel: sd over seeds as a share of the score (root mean square over states)")
print(f"{'budget':>7s} " + " ".join(f"{b:>8s}" for b in ("1-2", "3-4", "5-8", "9+", "all")) + "   states")
for b in sorted(by):
    if b in (1000, 3000, 5000, 10000, 30000, 100000):
        print(f"{b:7d} " + " ".join(f"{100*np.sqrt(np.mean(by[b][band])):7.2f}%" if by[b][band] else "       -" for band in ("1-2", "3-4", "5-8", "9+"))
              + f" {100*np.sqrt(np.mean(allb[b])):7.2f}%   {len(allb[b])}")

# the spread over worlds of one move's score in the bank, same bands (per-world sd as a share of the mean, rms)
import pickle
bank = pickle.load(open(Path(__file__).resolve().parents[1] / "out/frontier/bank.pkl", "rb"))
w = collections.defaultdict(list); wd = collections.defaultdict(list)
for r in bank:
    if r["arm"] in "BD" and r["all_moves"] and len(r["moves"]) >= 2:
        tl = r["turns_left"]
        band = "1-2" if tl <= 2 else "3-4" if tl <= 4 else "5-8" if tl <= 8 else "9+"
        x = r["x"].astype(float)
        m = x[:2].mean()
        w[band].append(x[0].var(ddof=1) / m**2); w["all"].append(x[0].var(ddof=1) / m**2)
        d = x[0] - x[1]
        wd[band].append(d.var(ddof=1) / m**2); wd["all"].append(d.var(ddof=1) / m**2)
print("bank: sd over worlds of the first move's score:   " + " ".join(f"{100*np.sqrt(np.mean(w[b])):7.2f}%" for b in ("1-2", "3-4", "5-8", "9+", "all")))
print("bank: sd over worlds of the top-two difference:   " + " ".join(f"{100*np.sqrt(np.mean(wd[b])):7.2f}%" for b in ("1-2", "3-4", "5-8", "9+", "all")))
