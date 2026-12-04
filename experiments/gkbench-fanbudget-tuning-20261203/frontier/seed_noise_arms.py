"""seed_noise_arms.py: the search-seed spread of each kernel arm of the kernel study's timed run (read-only), at
5,000 and 10,000 transitions: does a better search also have less luck?"""
import collections
import glob
import json
from pathlib import Path

import numpy as np

K = Path("<kernel study's stored control games>")
cv = collections.defaultdict(lambda: collections.defaultdict(list)); mean = collections.defaultdict(lambda: collections.defaultdict(list))
for f in sorted(glob.glob(str(K / "*.json"))):
    j = json.load(open(f))
    tl = j["meta"]["turns_left"]
    band = "1-4" if tl <= 4 else "5-8" if tl <= 8 else "9+"
    sc = collections.defaultdict(list)
    for r in j["rows"]:
        if r["status"] == 0:
            sc[(r["arm"], r["budget"])].append(r["score"])
    base = sc.get(("A", 10000))
    if not base or len(base) != 3:
        continue
    for (arm, b), v in sc.items():
        if b in (3000, 5000, 10000, 30000) and len(v) == 3 and np.mean(v) > 0:
            for bd in (band, "all"):
                cv[(arm, b)][bd].append(np.var(v, ddof=1) / np.mean(v) ** 2)
                mean[(arm, b)][bd].append(np.log(np.mean(v) / np.mean(base)))
print(f"{'arm':16s} {'budget':>6s} {'states':>6s}  seed sd % of score (rms): 1-4, 5-8, 9+, all   | mean score vs A at 10,000 (all, 9+)")
for (arm, b) in sorted(cv, key=lambda k: (k[1], k[0])):
    c = cv[(arm, b)]
    if len(c["all"]) < 150:
        continue
    print(f"{arm:16s} {b:6d} {len(c['all']):6d}  " + "  ".join(f"{100*np.sqrt(np.mean(c[bd])):6.2f}" if c[bd] else "     -" for bd in ("1-4", "5-8", "9+", "all"))
          + f"   | {100*np.mean(mean[(arm,b)]['all']):+6.2f} {100*np.mean(mean[(arm,b)]['9+']) if mean[(arm,b)]['9+'] else float('nan'):+6.2f}")
