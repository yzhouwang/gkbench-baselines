"""rows_cpu.py: where the CPU of a game goes, from the confirmation's rows played on the Mac (one machine, so CPU
is comparable): control against the tuned setting on the same deals, by decision path and by position in the game."""
import collections
import gzip
import json
import sys
import zlib
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]


def rows(path):
    with gzip.open(path, "rt") as f:
        try:
            for line in f:
                yield json.loads(line)
        except (EOFError, OSError, zlib.error):
            return


by = collections.defaultdict(dict)
for p in sys.argv[1:] or [REPO / "out/confirm/confirm-mac.jsonl.gz"]:
    for r in rows(p):
        by[r["unit"]][r["setting"]] = r
settings = collections.Counter(s for u in by.values() for s in u)
print("rows by setting:", dict(settings))
TUNED = "low-seq-z2+ord-32"
pairs = [(u["control"], u[TUNED]) for u in by.values() if "control" in u and TUNED in u]
print(len(pairs), "deals with both control and tuned on this machine")


def tot(rs, k):
    return float(np.sum([r[k] for r in rs]))


c = [a for a, b in pairs]; t = [b for a, b in pairs]
for name, rs in (("control", c), ("tuned", t)):
    n = len(rs)
    dec = sum(len(r["dvcpu"]) for r in rs)
    print(f"{name:8s} vcpu/game {tot(rs,'vcpu')/n:6.2f} s  decisions/game {dec/n:5.1f}  searched-decision vcpu {sum(sum(r['dvcpu']) for r in rs)/n:6.2f} s"
          f"  wa/game {tot(rs,'world_actions')/n:7.1f}  searches/game {tot(rs,'native_searches')/n:7.1f}  searches/wa {tot(rs,'native_searches')/tot(rs,'world_actions'):.2f}"
          f"  ms/wa {1e3*sum(sum(r['dvcpu']) for r in rs)/tot(rs,'world_actions'):.2f}  moves/game {np.mean([len(r['moves']) for r in rs]):.1f}")
print(f"ratio tuned/control: vcpu {tot(t,'vcpu')/tot(c,'vcpu'):.3f}  wa {tot(t,'world_actions')/tot(c,'world_actions'):.3f}  searches {tot(t,'native_searches')/tot(c,'native_searches'):.3f}")
# overhead outside the decisions: game vcpu minus the sum of decision vcpu
for name, rs in (("control", c), ("tuned", t)):
    print(name, "share of game vcpu outside the searched decisions:", round(1 - sum(sum(r["dvcpu"]) for r in rs) / tot(rs, "vcpu"), 3))

# by path
for name, rs in (("control", c), ("tuned", t)):
    agg = collections.defaultdict(lambda: [0, 0.0, 0])
    for r in rs:
        for k, cpu, wa in zip(r["dkind"], r["dvcpu"], r["dwa"]):
            a = agg[k]; a[0] += 1; a[1] += cpu; a[2] += wa
    T = sum(a[1] for a in agg.values()); N = sum(a[0] for a in agg.values())
    print(name, "by path (kind: share of decisions, share of CPU, wa a decision, ms a wa):",
          {k: (round(a[0] / N, 3), round(a[1] / T, 3), round(a[2] / a[0], 1), round(1e3 * a[1] / max(a[2], 1), 2)) for k, a in sorted(agg.items())})

# by position: decisions counted from the end of the game, in fifths of the game
for name, rs in (("control", c), ("tuned", t)):
    q = np.zeros(5); n = np.zeros(5); w = np.zeros(5)
    for r in rs:
        L = len(r["dvcpu"])
        for i, (cpu, wa) in enumerate(zip(r["dvcpu"], r["dwa"])):
            b = min(4, int(5 * i / L))
            q[b] += cpu; n[b] += 1; w[b] += wa
    print(name, "CPU share by fifth of the game (first to last):", np.round(q / q.sum(), 3), " ms/wa:", np.round(1e3 * q / w, 1))
# neff
neff = np.concatenate([r["dneff"] for r in c])
print("control: neff share <1.25 %.3f, 1.25-2.5 %.3f, >2.5 %.3f" % (np.mean(neff < 1.25), np.mean((neff >= 1.25) & (neff <= 2.5)), np.mean(neff > 2.5)))
bank = [r["bank_end"] for r in t]
print("tuned: bank at the end of a game: mean %.1f median %.0f max %d; expanded decisions a game %.3f" % (np.mean(bank), np.median(bank), max(bank), np.mean([r["alloc"]["expanded"] for r in t])))
print("control: bank end mean %.1f; expanded a game %.3f; screen %.2f early stops %.2f" % (np.mean([r["bank_end"] for r in c]), np.mean([r["alloc"]["expanded"] for r in c]), np.mean([r["alloc"]["screen"] for r in c]), np.mean([r["alloc"]["early_stop"] for r in c])))
print("tuned: screen %.2f early stops %.2f" % (np.mean([r["alloc"]["screen"] for r in t]), np.mean([r["alloc"]["early_stop"] for r in t])))
