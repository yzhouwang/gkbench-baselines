import csv, math, sys, importlib.util
import numpy as np
B = sys.argv[1]
spec = importlib.util.spec_from_file_location("bstats", B + "/eval/stats.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
G = list(csv.DictReader(open(B + "/results/pilot/pilot-g-deals.csv")))
arms = ["greedy21", "S0-f100", "S0-f100-s2", "M0-f100", "M0-f100-s2", "S21", "fan21_ledger", "greedy22_ledger"]
for r in G:
    for a in arms + ["rr"]: r[a] = int(r[a])
L = lambda v: math.log(max(1, v))
print("deals with any score < 1:")
for r in G:
    if any(r[a] < 1 for a in arms): print("  ", r["key"], r["collection"], r["family"], {a: r[a] for a in arms})
print("min scores per arm:", {a: sorted(r[a] for r in G)[:6] for a in arms})
def setavg(rows, floor=1):
    for r in rows:
        r["S_avg"] = math.exp((math.log(max(floor, r["S0-f100"])) + math.log(max(floor, r["S0-f100-s2"]))) / 2)
        r["M_avg"] = math.exp((math.log(max(floor, r["M0-f100"])) + math.log(max(floor, r["M0-f100-s2"]))) / 2)
def show(lbl, rows, a, b):
    s = S.summarise(S.tree(rows, a, b)); print(f"{lbl}: {s['point']:+.2f} [{s['lo']:+.2f}, {s['hi']:+.2f}]  " + " ".join(f"{c} {v['point']:+.1f}" for c, v in s["collections"].items()))
setavg(G)
show("P1 as reported", G, "S_avg", "M_avg")
clean = [r for r in G if all(r[a] >= 1 for a in arms)]
print("deals dropped:", len(G) - len(clean))
show("P1 without floor deals", clean, "S_avg", "M_avg")
for lbl, a, b in (("seed1", "S0-f100", "M0-f100"), ("seed2", "S0-f100-s2", "M0-f100-s2"), ("S s2 vs s1", "S0-f100", "S0-f100-s2"), ("M s2 vs s1", "M0-f100", "M0-f100-s2"),
                  ("S0-f100 vs 2.1", "greedy21", "S0-f100"), ("S0-f100-s2 vs 2.1", "greedy21", "S0-f100-s2"), ("M0-f100 vs 2.1", "greedy21", "M0-f100"), ("M0-f100-s2 vs 2.1", "greedy21", "M0-f100-s2"), ("S21 vs 2.1", "greedy21", "S21")):
    show(lbl + " reported", G, a, b); show(lbl + " without floor deals", clean, a, b)
# alternative floors: floor at 1000, and at the 1st percentile of positive scores
pos = sorted(v for r in G for v in (r["S0-f100"], r["S0-f100-s2"], r["M0-f100"], r["M0-f100-s2"]) if v > 0)
print("smallest positive scratch scores", pos[:10], "1st pct", pos[len(pos)//100])
class Fl:
    pass
for fl in (100, 1000, 10000):
    rows = [dict(r) for r in G]
    for r in rows:
        for a in arms: r[a] = max(fl, r[a])
    setavg(rows)
    show(f"P1 with floor {fl}", rows, "S_avg", "M_avg")
# arithmetic-mean ratio (collection-equal, family-equal mean of scores), no log
def arith(rows, a, b):
    from collections import defaultdict
    t = defaultdict(lambda: defaultdict(list))
    for r in rows: t[r["collection"]][r["family"]].append((r[a], r[b]))
    out = []
    for c, fs in t.items():
        ra = np.mean([np.mean([x[0] for x in v]) for v in fs.values()]); rb = np.mean([np.mean([x[1] for x in v]) for v in fs.values()])
        out.append(math.log(rb / ra))
    return 100 * (math.exp(np.mean(out)) - 1)
for r in G:
    r["S_am"] = (r["S0-f100"] + r["S0-f100-s2"]) / 2; r["M_am"] = (r["M0-f100"] + r["M0-f100-s2"]) / 2
print("arithmetic family-mean ratio M/S (collection-equal geometric over collections): %+.2f%%" % arith(G, "S_am", "M_am"))
print("  S21 vs 2.1 arithmetic: %+.2f%%" % arith(G, "greedy21", "S21"))
# sign test / median
x = np.asarray([L(r["M_avg"]) - L(r["S_avg"]) for r in G])
print("P1 x: mean", x.mean(), "median", np.median(x), "wins", (x > 0).sum(), "losses", (x < 0).sum(), "ties", (x == 0).sum())
print("top |x| deals:", sorted([(round(L(r['M_avg']) - L(r['S_avg']), 2), r["collection"], r["family"]) for r in G], key=lambda t: -abs(t[0]))[:12])
