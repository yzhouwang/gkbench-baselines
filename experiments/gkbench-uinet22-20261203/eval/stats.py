"""E2/E3 statistics of PLAN.md §6 from play_eval.py's output.

    stats.py EVAL.jsonl.gz OUT.json

Per deal x = log max(1, B) - log max(1, A) (E2: fan22 against fan21; E3: greedy22 against greedy21). Point: mean of x
per family, then per collection over its families, then over the collections (equal weight); reported as
exp(.) - 1. Interval: hierarchical paired bootstrap, 20,000 replicates, seed 20261203: within each collection the
families are resampled with replacement, and within every resampled family (each occurrence independently) its deals;
95 % percentile interval. Each collection is reported the same way. Also: FanBudget CPU ratio (S3), the share of
deals where the two FanBudget games differ at all, and where they first differ.
"""
import gzip
import json
import math
import sys
from collections import defaultdict

import numpy as np

REPS, SEED = 20000, 20261203


def load(path):
    rows = []
    with gzip.open(path, "rt") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    keys = [r["key"] for r in rows]
    if len(set(keys)) != len(keys):
        raise SystemExit("duplicate deals in " + path)
    return rows


def tree(rows, a, b):
    t = defaultdict(lambda: defaultdict(list))
    for r in rows:
        t[r["collection"]][r["family"]].append(math.log(max(1, r[b])) - math.log(max(1, r[a])))
    return {c: [np.asarray(v, float) for _, v in sorted(fs.items())] for c, fs in sorted(t.items())}


def point(fams):
    return float(np.mean([v.mean() for v in fams]))


def boot_collection(fams, rng, reps=None):
    """REPS bootstrap means of one collection: families resampled, then deals within every occurrence."""
    reps = reps or REPS
    n = np.asarray([len(v) for v in fams])
    flat = np.concatenate(fams)
    start = np.concatenate([[0], np.cumsum(n)[:-1]])
    out = np.empty(reps)
    F = len(fams)
    for r in range(reps):
        idx = rng.integers(F, size=F)
        lens = n[idx]
        pos = (rng.random(lens.sum()) * np.repeat(lens, lens)).astype(np.int64) + np.repeat(start[idx], lens)
        seg = np.concatenate([[0], np.cumsum(lens)[:-1]])
        out[r] = np.mean(np.add.reduceat(flat[pos], seg) / lens)
    return out


def boot_deals_only(t, seed=SEED, reps=None):
    """Sensitivity (fixed benchmark families): deals resampled within each family, families kept."""
    reps = reps or REPS
    rng = np.random.default_rng(seed)
    out = np.zeros(reps)
    for c, fams in t.items():
        acc = np.zeros(reps)
        for v in fams:
            idx = rng.integers(len(v), size=(reps, len(v)))
            acc += v[idx].mean(1)
        out += acc / len(fams)
    out /= len(t)
    return pct(np.quantile(out, 0.025)), pct(np.quantile(out, 0.975))


def leave_one_family_out(t):
    """The overall point with each family left out in turn: (min, max, the family whose removal moves it most)."""
    base = float(np.mean([point(f) for f in t.values()]))
    vals = []
    for c, fams in t.items():
        if len(fams) < 2:
            continue
        for i in range(len(fams)):
            rest = dict(t)
            rest[c] = fams[:i] + fams[i + 1:]
            vals.append((float(np.mean([point(f) for f in rest.values()])), c, i))
    lo, hi = min(vals), max(vals)
    worst = max(vals, key=lambda v: abs(v[0] - base))
    return dict(min=pct(lo[0]), max=pct(hi[0]), most_influential=f"{worst[1]} family #{worst[2]}", moved_to=pct(worst[0]))


def summarise(t, seed=SEED):
    rng = np.random.default_rng(seed)
    per, boots = {}, []
    for c, fams in t.items():
        b = boot_collection(fams, rng)
        boots.append(b)
        per[c] = dict(families=len(fams), deals=int(sum(len(v) for v in fams)), point=pct(point(fams)),
                      lo=pct(np.quantile(b, 0.025)), hi=pct(np.quantile(b, 0.975)))
    allb = np.mean(boots, axis=0)
    total = float(np.mean([point(f) for f in t.values()]))
    return dict(point=pct(total), lo=pct(np.quantile(allb, 0.025)), hi=pct(np.quantile(allb, 0.975)),
                collections=per)


def pct(x):
    return round(100 * (math.exp(float(x)) - 1), 3)


def main():
    rows = load(sys.argv[1])
    out = dict(deals=len(rows), reps=REPS, seed=SEED,
               E2=summarise(tree(rows, "fan21", "fan22")), E3=summarise(tree(rows, "greedy21", "greedy22")))
    for e, (a, b) in (("E2", ("fan21", "fan22")), ("E3", ("greedy21", "greedy22"))):
        t = tree(rows, a, b)
        out[e]["deals_only_interval"] = boot_deals_only(t)
        out[e]["leave_one_family_out"] = leave_one_family_out(t)
        out[e]["family_points"] = {c: [pct(v.mean()) for v in fams] for c, fams in t.items()}
        out[e]["log_floor_hits"] = sum(int(r[a] < 1) + int(r[b] < 1) for r in rows)
    cpu21 = sum(r["cpu_fan21"] for r in rows)
    cpu22 = sum(r["cpu_fan22"] for r in rows)
    out["S3_cpu_ratio"] = round(cpu22 / cpu21, 4)
    diff = [r for r in rows if r["first_diff"] is not None]
    out["diverged_share"] = round(len(diff) / len(rows), 4)
    out["first_diff_median"] = float(np.median([r["first_diff"] for r in diff])) if diff else None
    by = defaultdict(list)
    for r in rows:
        by[r["collection"]].append(r["first_diff"] is not None)
    out["diverged_by_collection"] = {c: round(sum(v) / len(v), 4) for c, v in sorted(by.items())}
    with open(sys.argv[2], "w") as fh:
        json.dump(out, fh, indent=1)
    for e in ("E2", "E3"):
        s = out[e]
        print(f"{e}: {s['point']:+.2f}% [{s['lo']:+.2f}, {s['hi']:+.2f}]")
        for c, v in s["collections"].items():
            print(f"   {c}: {v['point']:+.2f}% [{v['lo']:+.2f}, {v['hi']:+.2f}]  families {v['families']} deals {v['deals']}")
    print("S3 cpu ratio", out["S3_cpu_ratio"], "diverged", out["diverged_share"])


if __name__ == "__main__":
    main()
