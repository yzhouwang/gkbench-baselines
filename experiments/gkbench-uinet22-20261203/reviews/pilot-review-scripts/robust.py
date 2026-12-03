import csv, json, math, sys, importlib.util
from collections import defaultdict
import numpy as np
B = sys.argv[1]
spec = importlib.util.spec_from_file_location("bstats", B + "/eval/stats.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
def rd(name):
    with open(f"{B}/results/pilot/{name}") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        for k, v in r.items():
            if k in ("key", "collection", "family"): continue
            if v == "": r[k] = None
            elif k.startswith("cpu"): r[k] = float(v)
            else: r[k] = int(v)
    return rows
G, H, F = rd("pilot-g-deals.csv"), rd("pilot-h-deals.csv"), rd("pilot-f-deals.csv")
L = lambda v: math.log(max(1, v))
for R in (G, H):
    for r in R:
        r["S_avg"] = math.exp((L(r["S0-f100"]) + L(r["S0-f100-s2"])) / 2)
        r["M_avg"] = math.exp((L(r["M0-f100"]) + L(r["M0-f100-s2"])) / 2)
        r["question"] = r["key"].split(":")[2]
def fe(rows, a, b):
    s = S.summarise(S.tree(rows, a, b)); return s
def show(lbl, s): print(f"{lbl}: {s['point']:+.2f} [{s['lo']:+.2f}, {s['hi']:+.2f}]")
colls = sorted({r["collection"] for r in G})
print("== leave-one-collection-out (G)")
for lbl, a, b, rows in (("P1 M vs S", "S_avg", "M_avg", G), ("S21 vs 2.1", "greedy21", "S21", G), ("S21 vs 2.2", "greedy22_ledger", "S21", G),
                        ("2.2 vs 2.1 (ledger, this subset)", "greedy21", "greedy22_ledger", G), ("P4 fan_pick vs fan21", "fan21", "fan_pick", F)):
    show(lbl + " all", fe(rows, a, b))
    for c in colls:
        show(f"   without {c}", fe([r for r in rows if r["collection"] != c], a, b))
print("== leave-one-family-out, deals-only")
for lbl, a, b, rows in (("P1", "S_avg", "M_avg", G), ("S21 vs 2.1", "greedy21", "S21", G), ("P4", "fan21", "fan_pick", F)):
    t = S.tree(rows, a, b)
    print(lbl, "LOFO", S.leave_one_family_out(t), "deals-only CI", S.boot_deals_only(t))
print("== P1 family points hajime", [(S.pct(v.mean()), len(v)) for v in S.tree(G, "S_avg", "M_avg")["hajime"]])
print("== cross seed pairings M_i vs S_j (G)")
for m in ("M0-f100", "M0-f100-s2"):
    for s in ("S0-f100", "S0-f100-s2"):
        show(f"{m} vs {s}", fe(G, s, m))
print("== halves by rr")
for lbl, a, b in (("P1", "S_avg", "M_avg"), ("S21 vs 2.1", "greedy21", "S21"), ("S s2 vs s1", "S0-f100", "S0-f100-s2")):
    show(lbl + " rr<256", fe([r for r in G if r["rr"] < 256], a, b)); show(lbl + " rr>=256", fe([r for r in G if r["rr"] >= 256], a, b))
print("== P1 P(boot>0), P(boot>=2%)")
t = S.tree(G, "S_avg", "M_avg"); rng = np.random.default_rng(S.SEED)
bt = np.mean([S.boot_collection(f, rng) for f in t.values()], axis=0)
print("P(>0)", (bt > 0).mean(), "P(>log1.02)", (bt > math.log(1.02)).mean(), "boot sd (log)", bt.std())
# seed noise magnitudes
def pt(a, b, rows=G): 
    t = S.tree(rows, a, b); return float(np.mean([S.point(f) for f in t.values()]))
ds, dm = pt("S0-f100", "S0-f100-s2"), pt("M0-f100", "M0-f100-s2")
print("seed diffs log: S", ds, "M", dm, "-> one-net seed sd est S", abs(ds)/math.sqrt(2), "M", abs(dm)/math.sqrt(2),
      " seed-SE of (Mavg-Savg) using own:", math.sqrt((ds**2)/4 + (dm**2)/4), "using pooled:", math.sqrt(((ds**2+dm**2)/2)/2))
print("== H: M vs S and others")
def de(rows, a, b, cluster=None, reps=20000):
    x = np.asarray([L(r[b]) - L(r[a]) for r in rows]); rng = np.random.default_rng(S.SEED)
    if cluster is None:
        boot = np.asarray([x[rng.integers(len(x), size=len(x))].mean() for _ in range(reps)])
    else:
        g = defaultdict(list)
        for i, r in enumerate(rows): g[r[cluster]].append(i)
        gs = [np.asarray(v) for v in g.values()]
        sums = np.asarray([x[v].sum() for v in gs]); ns = np.asarray([len(v) for v in gs])
        idx = rng.integers(len(gs), size=(reps, len(gs)))
        boot = sums[idx].sum(1) / ns[idx].sum(1)
    return f"{S.pct(x.mean()):+.2f} [{S.pct(np.quantile(boot,.025)):+.2f}, {S.pct(np.quantile(boot,.975)):+.2f}]"
for lbl, a, b in (("M vs S seed-mean", "S_avg", "M_avg"), ("M s1 vs S s1", "S0-f100", "M0-f100"), ("M s2 vs S s2", "S0-f100-s2", "M0-f100-s2"),
                  ("S s2 vs s1", "S0-f100", "S0-f100-s2"), ("M s2 vs s1", "M0-f100", "M0-f100-s2"),
                  ("S21 vs 2.1", "greedy21", "S21"), ("S21 vs 2.2", "greedy22_ledger", "S21"), ("2.2 vs 2.1", "greedy21", "greedy22_ledger"),
                  ("fan21 vs 2.1", "greedy21", "fan21_ledger")):
    print(f"H {lbl}: deal-eq iid {de(H,a,b)} | question-cluster {de(H,a,b,'question')} | family-cluster {de(H,a,b,'family')}")
    show(f"     family-equal", fe(H, a, b))
print("H questions", len({r['question'] for r in H}), "families", len({r['family'] for r in H}))
print("G hif collection only: S21 vs 2.1"); show("  ", fe([r for r in G if r["collection"] == "hif"], "greedy21", "S21"))
print("G hif collection only: M vs S"); show("  ", fe([r for r in G if r["collection"] == "hif"], "S_avg", "M_avg"))
print("overlap of G hif families with H families:", len({r['family'] for r in G if r['collection']=='hif'} & {r['family'] for r in H}))
# captured share CI (paired bootstrap of the ratio), G family-equal
print("== captured share CI")
def paired_ratio(rows, a, num, den, reps=20000):
    tn, td = S.tree(rows, a, num), S.tree(rows, a, den)
    rng = np.random.default_rng(S.SEED); N = np.zeros(reps); D = np.zeros(reps)
    for c in tn:
        fn, fd = tn[c], td[c]; Fn = len(fn)
        for r in range(reps):
            idx = rng.integers(Fn, size=Fn); a_, b_ = 0.0, 0.0
            for i in idx:
                j = rng.integers(len(fn[i]), size=len(fn[i])); a_ += fn[i][j].mean(); b_ += fd[i][j].mean()
            N[r] += a_ / Fn; D[r] += b_ / Fn
    q = N / D
    return np.quantile(q, .025), np.quantile(q, .975)
print("G share CI", paired_ratio(G, "greedy21", "S21", "fan21_ledger", reps=4000))
x1 = np.asarray([L(r["S21"]) - L(r["greedy21"]) for r in H]); x2 = np.asarray([L(r["fan21_ledger"]) - L(r["greedy21"]) for r in H])
rng = np.random.default_rng(1); idx = rng.integers(480, size=(20000, 480)); q = x1[idx].mean(1) / x2[idx].mean(1)
print("H share CI", np.quantile(q, .025), np.quantile(q, .975))
# win/tie/loss and arithmetic means
print("== wins/ties/losses, arithmetic means")
def wtl(rows, a, b): return (sum(r[b] > r[a] for r in rows), sum(r[b] == r[a] for r in rows), sum(r[b] < r[a] for r in rows))
print("G S21 vs 2.1", wtl(G, "greedy21", "S21"), "S21 vs 2.2", wtl(G, "greedy22_ledger", "S21"), "M_avg vs S_avg", wtl(G, "S_avg", "M_avg"))
print("H S21 vs 2.1", wtl(H, "greedy21", "S21"), " F fanpick vs fan21", wtl(F, "fan21", "fan_pick"))
for c in ("greedy21", "greedy22_ledger", "S21", "S0-f100", "S0-f100-s2", "M0-f100", "M0-f100-s2", "fan21_ledger"):
    print(c, "G mean", round(np.mean([r[c] for r in G])), "H mean", round(np.mean([r[c] for r in H])))
# identical-score share between S21 and 2.1 greedy
print("== extreme deals: P1 x distribution")
x = np.asarray([L(r["M_avg"]) - L(r["S_avg"]) for r in G]); print("x quantiles", np.quantile(x, [0, .01, .05, .5, .95, .99, 1]), "sd", x.std())
for c in colls:
    xs = np.asarray([L(r["M_avg"]) - L(r["S_avg"]) for r in G if r["collection"] == c]); print(c, "deal-mean", S.pct(xs.mean()), "sd", round(xs.std(), 3), "median", S.pct(np.median(xs)))
# first_diff
fd = [r["first_diff"] for r in F if r["first_diff"] is not None]
print("first_diff n", len(fd), "median", np.median(fd), "share", len(fd)/len(F))
