"""votes_read.py ROWS: what the reconciliation's vote comparisons cost and decide (rows of a reuse_log setting).

A conflict node: worlds on one public screen whose own lines start with different moves. The search tries the two
most-voted moves on every world of the node (a repair for each world that did not vote for the move) and keeps the
one with the larger sum. This reads, by how lopsided the vote was: how many repairs the node cost, how often the
less-voted move won, and by how much; and so what a rule "follow a clear majority without comparing" would save and
lose. Also the transposition log: decisions whose two candidates lead into each other."""
import collections
import statistics
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from fbtune.rows import read_strict     # noqa: E402

rows = read_strict(sys.argv[1])
searches = sum(r["native_searches"] for r in rows)
nodes = []
for r in rows:
    for d in r.get("dvotes", []):
        nodes.extend(d)
print(f"games {len(rows)}; kernel searches {searches}; conflict nodes {len(nodes)}")
rep_all = sum((n - top) + (n - sec) for n, top, sec, *_ in nodes)
print(f"repairs at conflict nodes {rep_all} ({rep_all / searches:.3f} of all searches); "
      f"for the most-voted move {sum(n - top for n, top, *_ in nodes) / searches:.3f}, for the other {sum(n - sec for n, _t, sec, *_ in nodes) / searches:.3f}")
edges = [0.0, 0.5, 0.6, 0.7, 0.8, 0.9, 1.01]
print(f"{'top share':>11} {'nodes':>6} {'share':>6} {'repairs':>8} {'minority wins':>13} {'its margin':>10} {'saved':>7} {'lost value':>10}")
tot_score = sum(max(st, ss) for *_x, st, ss, _d in nodes) or 1
for lo, hi in zip(edges, edges[1:]):
    g = [v for v in nodes if lo <= v[1] / v[0] < hi]
    if not g:
        continue
    rep = sum((n - top) + (n - sec) for n, top, sec, *_ in g)
    wins = [v for v in g if not v[4]]
    margin = statistics.fmean((v[6] - v[5]) / max(v[5], 1) for v in wins) if wins else float("nan")
    saved = sum(n - sec for n, _t, sec, *_ in g)        # the repairs spent on trying the less-voted move
    lost = sum(v[6] - v[5] for v in wins) / sum(max(v[5], v[6]) for v in g)
    print(f"{lo:>5.1f}-{min(hi, 1.0):<5.1f} {len(g):>6} {len(g) / len(nodes):>6.3f} {rep / searches:>8.3f} {len(wins) / len(g):>13.3f} "
          f"{100 * margin:>+9.2f}% {saved / searches:>7.3f} {100 * lost:>+9.3f}%")
print("cumulative: follow the majority without comparing when its share is at least t")
for t in (0.5, 0.6, 0.7, 0.75, 0.8, 0.9):
    g = [v for v in nodes if v[1] / v[0] >= t]
    saved = sum(n - sec for n, _t, sec, *_ in g)
    wins = [v for v in g if not v[4]]
    lost = sum(v[6] - v[5] for v in wins) / tot_score
    print(f"  t {t:.2f}: nodes {len(g) / len(nodes):.3f}; searches saved {saved / searches:.3f}; "
          f"the minority would have won {len(wins) / max(1, len(g)):.3f}; value given up {100 * lost:+.3f} % of the nodes' scores")
by_n = collections.Counter()
for v in nodes:
    by_n[(v[0] >= 16, min(v[7], 3))] += (v[0] - v[1]) + (v[0] - v[2])
print("repairs by node size and depth:", {f"{'n>=16' if a else 'n<16'} depth {d}": round(c / rep_all, 3) for (a, d), c in sorted(by_n.items())})

# transpositions
x = []
for r in rows:
    for d in r.get("dxl", []):
        x.append((d, r["dvcpu"][d[0]], r["dkind"][d[0]]))
if x:
    cpu = sum(v for _d, v, _k in x)
    print(f"\ntwo-candidate decisions with a log {len(x)}")
    for name, test in (("each leads into the other (all worlds or compared)", lambda d: d[1] and d[2]),
                       ("each leads into the other, all worlds both ways", lambda d: d[1] == 1 and d[2] == 1),
                       ("one way only", lambda d: bool(d[1]) != bool(d[2])),
                       ("neither", lambda d: not d[1] and not d[2])):
        g = [(d, v) for d, v, _k in x if test(d)]
        if not g:
            continue
        az = [abs(d[3]) for d, _v in g]
        ar = [abs(d[4]) for d, _v in g]
        print(f"  {name}: {len(g) / len(x):.3f} of decisions, {sum(v for _d, v in g) / cpu:.3f} of their CPU; "
              f"|z| median {statistics.median(az):.2f}, share with |z| >= 2 {sum(z >= 2 for z in az) / len(az):.3f}; "
              f"|relative difference| median {100 * statistics.median(ar):.2f} %, mean {100 * statistics.fmean(ar):.2f} %")
