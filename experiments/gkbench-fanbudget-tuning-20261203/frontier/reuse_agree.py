"""reuse_agree.py: at decisions that follow another in the same turn with nothing revealed, how often the move the
previous search had settled (votes, then the two most voted compared by sums, 32 worlds) equals the move of a new
search of the proposer's first two on 32 other worlds; and how often two such new searches on different worlds
agree with each other (the noise level of the comparison). Also the judged value of each pick. For the shadow run."""
import collections
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sim

rows, games = sim.load("BD")
rng = np.random.default_rng(4)
c = collections.Counter()
gain = collections.defaultdict(float)
kinds = collections.Counter()
for g in games.values():
    for r in g:
        if not r.get("cont") or r["neff"] < sim.TUNED["low_gate"] or len(r["moves"]) < 2:
            continue
        for _ in range(8):
            d = sim.Draw(r, rng)
            M = len(r["moves"])
            V = np.stack([d.vals(m, 0, 32) for m in range(M)])
            votes = np.bincount(V.argmax(axis=0), minlength=M)
            cand = [x for x in sorted(range(M), key=lambda m: (-votes[m], m))[:2] if votes[x] > 0]
            plan = max(cand, key=lambda x: (V[x].sum(), -x))
            f1 = int(np.argmax([d.vals(m, 32, 64).sum() for m in (0, 1)]))
            f0 = int(np.argmax([V[m].sum() for m in (0, 1)]))
            c["n"] += 1
            c["plan=fresh"] += plan == f1
            c["fresh=fresh'"] += f0 == f1
            c["unanimous"] += len(cand) == 1
            c["plan in proposer's two"] += plan < 2
            c["plan=fresh | plan in two"] += (plan == f1) and plan < 2
            j = d.judge
            gain["plan"] += 100 * (j[plan] / max(j[f1], 1) - 1)
            if plan != f1:
                kinds[("in two" if plan < 2 else "third or later")] += 1
                gain["differs: " + ("in two" if plan < 2 else "third or later")] += 100 * (j[plan] / max(j[f1], 1) - 1)
n = c["n"]
print(f"decisions x repetitions {n}")
for k in ("plan=fresh", "fresh=fresh'", "unanimous", "plan in proposer's two"):
    print(f"  {k:28s} {c[k] / n:.3f}")
print(f"  plan=fresh given the plan's move is one of the proposer's two: {c['plan=fresh | plan in two'] / c[chr(112) + 'lan in proposer' + chr(39) + 's two']:.3f}")
print(f"  judged gain of the plan's pick over the new search's, % a decision of this kind: {gain['plan'] / n:+.3f}")
for k, v in kinds.items():
    print(f"    where they differ and the plan's move is {k}: {v / n:.3f} of decisions, mean judged gain {gain['differs: ' + k] / v:+.2f} %")
