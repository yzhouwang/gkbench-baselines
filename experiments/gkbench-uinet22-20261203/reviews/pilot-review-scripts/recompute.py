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
print("rows", len(G), len(H), len(F), "unique keys", len({r['key'] for r in G}), len({r['key'] for r in H}), len({r['key'] for r in F}))
from collections import Counter
for nm, R in (("G", G), ("H", H), ("F", F)):
    c = Counter(r["collection"] for r in R)
    fam = defaultdict(set)
    for r in R: fam[r["collection"]].add(r["family"])
    print(nm, dict(c), {k: len(v) for k, v in fam.items()}, "rr range", min(r['rr'] for r in R), max(r['rr'] for r in R))
# replay checks
print("G greedy21 != ledger:", sum(r["greedy21"] != r["greedy21_ledger"] for r in G))
print("H greedy21 != ledger:", sum(r["greedy21"] != r["greedy21_ledger"] for r in H))
print("F fan21 != ledger:", sum(r["fan21"] != r["fan21_ledger"] for r in F), " F greedy21 != ledger:", sum(r["greedy21"] != r["greedy21_ledger"] for r in F))
gk = {r["key"]: r for r in G}
shared = [r for r in F if r["key"] in gk]
print("F keys in G:", len(shared), " greedy_pick != G S21:", sum(r["greedy_pick"] != gk[r["key"]]["S21"] for r in shared))
print("F vs G: fan21_ledger differ:", sum(r["fan21_ledger"] != gk[r["key"]]["fan21_ledger"] for r in shared), "greedy21 differ", sum(r["greedy21"] != gk[r["key"]]["greedy21"] for r in shared))
allcols = [k for k in G[0] if k not in ("key","collection","family","rr")]
print("floor hits (score<1): G", {c: sum(r[c] < 1 for r in G) for c in allcols if any(r[c] < 1 for r in G)},
      "H", {c: sum(r[c] < 1 for r in H) for c in allcols if any(r[c] < 1 for r in H)},
      "F", {c: sum(r[c] < 1 for r in F) for c in ("fan21","fan_pick","greedy21","greedy_pick") if any(r[c] < 1 for r in F)})

L = lambda v: math.log(max(1, v))
for r in G:
    r["S_avg"] = math.exp((L(r["S0-f100"]) + L(r["S0-f100-s2"])) / 2)
    r["M_avg"] = math.exp((L(r["M0-f100"]) + L(r["M0-f100-s2"])) / 2)
for r in H:
    r["S_avg"] = math.exp((L(r["S0-f100"]) + L(r["S0-f100-s2"])) / 2)
    r["M_avg"] = math.exp((L(r["M0-f100"]) + L(r["M0-f100-s2"])) / 2)

# --- own implementation
def own_tree(rows, a, b):
    t = defaultdict(lambda: defaultdict(list))
    for r in rows:
        t[r["collection"]][r["family"]].append(L(r[b]) - L(r[a]))
    return {c: {f: np.array(v) for f, v in sorted(fs.items())} for c, fs in sorted(t.items())}
def own_point(t, colls=None):
    return float(np.mean([np.mean([v.mean() for v in fs.values()]) for c, fs in t.items() if colls is None or c in colls]))
def own_boot(t, reps=20000, seed=777, colls=None):
    rng = np.random.default_rng(seed)
    acc = np.zeros(reps); n = 0
    per = {}
    for c, fs in t.items():
        if colls is not None and c not in colls: continue
        fams = list(fs.values()); Fn = len(fams)
        out = np.empty(reps)
        for r in range(reps):
            pick = rng.integers(Fn, size=Fn)
            out[r] = np.mean([fams[i][rng.integers(len(fams[i]), size=len(fams[i]))].mean() for i in pick])
        per[c] = out; acc += out; n += 1
    return acc / n, per
pc = lambda x: 100 * (math.exp(x) - 1)
def own(rows, a, b, label, reps=20000, show_coll=False):
    t = own_tree(rows, a, b)
    bt, per = own_boot(t, reps)
    s = f"{label}: own point {pc(own_point(t)):+.3f} own-boot [{pc(np.quantile(bt,.025)):+.2f}, {pc(np.quantile(bt,.975)):+.2f}]"
    ref = S.summarise(S.tree(rows, a, b))
    s += f" | stats.py {ref['point']:+.3f} [{ref['lo']:+.3f}, {ref['hi']:+.3f}]"
    print(s)
    if show_coll:
        for c, v in ref["collections"].items():
            print(f"     {c}: {v['point']:+.3f} [{v['lo']:+.3f}, {v['hi']:+.3f}] fam {v['families']} deals {v['deals']}")
    return ref
def deal_eq(rows, a, b):
    x = np.asarray([L(r[b]) - L(r[a]) for r in rows])
    rng = np.random.default_rng(S.SEED)
    boot = np.asarray([x[rng.integers(len(x), size=len(x))].mean() for _ in range(S.REPS)])
    return x.mean(), S.pct(x.mean()), S.pct(np.quantile(boot, .025)), S.pct(np.quantile(boot, .975))

print("\n== P1")
p1 = own(G, "S_avg", "M_avg", "M vs S seed-mean", show_coll=True)
own(G, "S0-f100", "M0-f100", "seed1")
own(G, "S0-f100-s2", "M0-f100-s2", "seed2")
own(G, "S0-f100", "S0-f100-s2", "S s2 vs s1")
own(G, "M0-f100", "M0-f100-s2", "M s2 vs s1")
print("\n== P3 G")
for a in ["S0-f100", "S0-f100-s2", "M0-f100", "M0-f100-s2", "S21"]:
    own(G, "greedy21", a, f"{a} vs 2.1", show_coll=(a == "S21"))
    own(G, "greedy22_ledger", a, f"{a} vs 2.2")
fg = own(G, "greedy21", "fan21_ledger", "Fan(2.1) vs 2.1")
tg = own_tree(G, "greedy21", "S21"); tf = own_tree(G, "greedy21", "fan21_ledger")
print("captured share G:", round(own_point(tg) / own_point(tf), 4))
print("\n== P3 H")
for a in ["S0-f100", "S0-f100-s2", "M0-f100", "M0-f100-s2", "S21", "fan21_ledger"]:
    m, p, lo, hi = deal_eq(H, "greedy21", a)
    print(f"{a} vs 2.1 deal-eq: {p:+.3f} [{lo:+.3f}, {hi:+.3f}]  meanlog {m:.6f}")
own(H, "greedy21", "S21", "H S21 family-equal")
own(H, "greedy21", "fan21_ledger", "H fan21 family-equal")
ms, *_ = deal_eq(H, "greedy21", "S21"); mf, *_ = deal_eq(H, "greedy21", "fan21_ledger")
print("captured share H:", round(ms / mf, 4))
print("\n== P4")
own(F, "fan21", "fan_pick", "Fan(S21) vs Fan(2.1)", show_coll=True)
print("cpu ratio", round(sum(r["cpu_fan_pick"] for r in F) / sum(r["cpu_fan21"] for r in F), 4),
      "first_diff not None:", sum(r["first_diff"] is not None for r in F), "fan scores differ:", sum(r["fan21"] != r["fan_pick"] for r in F))
print("cpu hours fan21", sum(r["cpu_fan21"] for r in F)/3600, "pick", sum(r["cpu_fan_pick"] for r in F)/3600)
