"""timing_read.py ROWS [REF]: CPU of each setting against a reference setting on the deals both played in one
timing sample (settings interleaved by deal on one machine, no decision cache). Ratio of totals with a bootstrap
over deals; also the ratios of kernel searches and world-actions, which are exact."""
import random
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from fbtune.rows import read_strict     # noqa: E402

rows = read_strict(sys.argv[1])
ref = sys.argv[2] if len(sys.argv) > 2 else "low-seq-z2+ord-32"
by = defaultdict(dict)
for r in rows:
    by[r["setting"]][r["unit"]] = r
if any(r.get("cache_hits") for r in rows):
    print("WARNING: cache hits in a timing sample")
rng = random.Random(20261204)
print(f"reference {ref}: {len(by[ref])} games, {sum(r['cpu'] for r in by[ref].values()) / len(by[ref]):.2f} CPU-s a game")
for s in sorted(by):
    if s == ref:
        continue
    units = sorted(set(by[s]) & set(by[ref]))
    a = [by[s][u]["cpu"] for u in units]
    b = [by[ref][u]["cpu"] for u in units]
    point = sum(a) / sum(b)
    boots = []
    for _ in range(4000):
        idx = [rng.randrange(len(units)) for _ in units]
        boots.append(sum(a[i] for i in idx) / sum(b[i] for i in idx))
    boots.sort()
    se = sum(by[s][u]["native_searches"] for u in units) / sum(by[ref][u]["native_searches"] for u in units)
    wa = sum(by[s][u]["world_actions"] for u in units) / sum(by[ref][u]["world_actions"] for u in units)
    reused = sum(by[s][u]["dkind"].count("r") for u in units) / sum(len(by[s][u]["dkind"]) for u in units)
    step = max(max(by[s][u]["dcpu"], default=0) for u in units)
    print(f"{s:20s} deals {len(units):3d}  CPU x {point:.3f} [{boots[100]:.3f}, {boots[3899]:.3f}]  kernel searches x {se:.3f}  "
          f"world-actions x {wa:.3f}  reused {reused:.3f}  {sum(a) / len(a):.2f} CPU-s a game  worst step {step:.1f} s "
          f"(reference {max(max(by[ref][u]['dcpu'], default=0) for u in units):.1f} s)")
