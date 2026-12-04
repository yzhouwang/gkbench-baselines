"""shadow_read.py ROWS: a shadow run of turn-plan reuse against the stored rows of the tuned setting (same score, moves
and logical work), and what the recorded plans would have done: how often a recorded move exists, why not, how it was
settled, how often it equals the search's pick, and (probe runs) how the two compare on new worlds."""
import collections
import glob
import statistics
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from fbtune.rows import read_strict     # noqa: E402

T = "low-seq-z2+ord-32"
stored = {}
for f in sorted(glob.glob(str(REPO / "out/confirm/**/*.jsonl.gz"), recursive=True)) + [str(REPO / "out/pilot/timing.jsonl.gz")]:
    for r in read_strict(f):
        if r["setting"] == T:
            stored[r["unit"]] = r
rows = read_strict(sys.argv[1])
bad = miss = 0
why = collections.Counter()
cells = collections.defaultdict(lambda: dict(n=0, agree=0, inmenu=0, cpu=0.0, probes=[], out=[]))
tot_cpu = 0.0
dec = 0


def bucket(n):
    return "8" if n < 16 else "16" if n < 24 else "24-32" if n <= 32 else "40-64" if n <= 64 else ">64"


for r in rows:
    s = stored.get(r["unit"])
    if s is None:
        miss += 1
        continue
    probe_wa = sum(64 for x in r.get("dpx", []) if x is not None)
    if (s["score"], s["moves"]) != (r["score"], r["moves"]) or s["dkind"] != r["dkind"]:
        bad += 1
        print("MISMATCH", r["unit"], s["score"], r["score"])
        continue
    for i, (k, p, pin, n, w, kind, px) in enumerate(zip(r["dkind"], r["dplan"], r["dpin"], r["dpn"], r["dwhy"],
                                                         r["dpk"], r["dpx"])):
        v = s["dvcpu"][i]               # the tuned row's CPU of this decision (the shadow's includes its probe)
        dec += 1
        tot_cpu += v
        why[w or "usable"] += 1
        if p < 0:
            continue
        for key in ((bucket(n), kind), (bucket(n), "*"), ("*", kind), ("*", "*"), ("path " + k, "*")):
            c = cells[key]
            c["n"] += 1
            c["agree"] += p
            c["inmenu"] += int(pin == 1)
            c["cpu"] += v
            if p == 0:
                if px is not None:
                    c["probes"].append(px)
                    if pin != 1:
                        c["out"].append(px)
print(f"games {len(rows)}; not stored {miss}; differ from the stored tuned rows {bad}; searched decisions {dec}")
print("why no recorded move:", ", ".join(f"{k} {v} ({v / dec:.3f})" for k, v in why.most_common()))
print(f"{'worlds':>7} {'kind':>4} {'n':>5} {'share':>6} {'cpu':>6} {'=pick':>6} {'in menu':>7} {'probes':>6} "
      f"{'probe mean':>10} {'se':>7} {'gain/dec':>9} {'outside n':>9} {'mean':>8}")


def line(key):
    c = cells[key]
    if not c["n"]:
        return
    pr = c["probes"]
    m = statistics.fmean(pr) if pr else float("nan")
    se = statistics.stdev(pr) / len(pr) ** 0.5 if len(pr) > 1 else float("nan")
    gain = sum(pr) / c["n"]             # per recorded decision: the probe where the moves differ, 0 where equal
    o = c["out"]
    print(f"{key[0]:>7} {key[1]:>4} {c['n']:>5} {c['n'] / dec:>6.3f} {c['cpu'] / tot_cpu:>6.3f} "
          f"{c['agree'] / c['n']:>6.3f} {c['inmenu'] / c['n']:>7.3f} {len(pr):>6} {100 * m:>+9.2f}% {100 * se:>6.2f}% "
          f"{100 * gain:>+8.3f}% {len(o):>9} {100 * statistics.fmean(o) if o else float('nan'):>+7.2f}%")


for key in sorted(cells, key=lambda k: (k[0].startswith("path"), k[0] == "*", k[0], k[1])):
    line(key)
