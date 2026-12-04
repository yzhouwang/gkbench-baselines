"""Paired statistics of the study (PLAN.md §4), as uinet22-20261203/eval/stats.py (copied functions marked).

Per deal x = log max(1, B) - log max(1, A). Point: mean of x per family, then per collection over its families, then
over the collections (equal weight); reported as exp(.) - 1 in percent. Interval: hierarchical paired bootstrap:
within each collection the families are resampled with replacement, and within every resampled family (each
occurrence independently) its deals; 95 % percentile interval. A single-collection set (the HIF core) is reported
family-equal and deal-equal (the site's weighting: every deal counts once).

    stats.py compare ROWS.jsonl.gz[,MORE...] --a SETTING|fan21 --b SETTING [--reps N] [--deal-equal]

"fan21" as A means E2's recorded frozen FanBudget (uinet22-20261203/out/e2-final/e2.jsonl.gz), matched by unit key.
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

REPS, SEED = 20000, 20261203
REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
E2 = REPO.parent / "uinet22-20261203/out/e2-final/e2.jsonl.gz"


def read_rows(paths):
    """Every row of PATHS; one truncated last line a file is allowed, a bad line elsewhere refuses (amendment 1).
    Completeness and duplicates are fbtune/rows.py's job; verdicts load through it."""
    from fbtune.rows import read_strict
    rows = []
    for path in paths:
        rows += read_strict(path)
    return rows


_E2 = None


def e2_control():
    """unit key -> recorded fan21 row (score, moves, collection, family, rr)."""
    global _E2
    if _E2 is None:
        _E2 = {}
        with gzip.open(E2, "rt") as fh:
            for line in fh:
                r = json.loads(line)
                _E2[r["key"]] = dict(score=r["fan21"], moves=r["moves_fan21"], collection=r["collection"],
                                     family=r["family"], rr=r["rr"], cpu=r["cpu_fan21"])
    return _E2


def pairs(rows, a, b):
    """{unit: (collection, family, score_a, score_b, question)} for units that have both arms (A may be 'fan21').
    Duplicate rows of a (setting, unit) must agree in score, or it refuses (amendment 1)."""
    by = defaultdict(dict)
    meta = {}
    for r in rows:
        old = by[r["unit"]].get(r["setting"])
        if old is not None and old != r["score"]:
            raise SystemExit(f"conflicting duplicate rows for ({r['setting']}, {r['unit']})")
        by[r["unit"]][r["setting"]] = r["score"]
        meta[r["unit"]] = (r["collection"], r["family"], r["question"])
    out = {}
    ctl = e2_control() if a == "fan21" else None
    for u, d in by.items():
        if b not in d:
            continue
        if ctl is not None:
            if u not in ctl:
                continue
            sa = ctl[u]["score"]
        elif a in d:
            sa = d[a]
        else:
            continue
        c, f, q = meta[u]
        out[u] = (c, f, sa, d[b], q)
    return out


def tree(pr):                                           # uinet22 eval/stats.py tree(), on pairs
    t = defaultdict(lambda: defaultdict(list))
    for c, f, sa, sb, *_q in pr.values():
        t[c][f].append(math.log(max(1, sb)) - math.log(max(1, sa)))
    return {c: [np.asarray(v, float) for _, v in sorted(fs.items())] for c, fs in sorted(t.items())}


def point(fams):                                        # copied
    return float(np.mean([v.mean() for v in fams]))


def boot_collection(fams, rng, reps=None):              # copied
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


def pct(x):
    return round(100 * (math.exp(float(x)) - 1), 3)


def exact(pt, lo, hi):
    """Unrounded percentages for decisions (results review P0: compare before rounding; pct() is for display)."""
    f = lambda x: 100 * (math.exp(float(x)) - 1)       # noqa: E731
    return dict(point_x=f(pt), lo_x=f(lo), hi_x=f(hi))


def summarise(t, seed=SEED, reps=REPS):
    """Collection-equal point, interval and SE (log scale) and each collection's."""
    rng = np.random.default_rng(seed)
    per, boots = {}, []
    for c, fams in t.items():
        b = boot_collection(fams, rng, reps)
        boots.append(b)
        per[c] = dict(families=len(fams), deals=int(sum(len(v) for v in fams)), point=pct(point(fams)),
                      lo=pct(np.quantile(b, 0.025)), hi=pct(np.quantile(b, 0.975)), se_log=float(np.std(b)))
    allb = np.mean(boots, axis=0)
    total = float(np.mean([point(f) for f in t.values()]))
    return dict(point=pct(total), lo=pct(np.quantile(allb, 0.025)), hi=pct(np.quantile(allb, 0.975)),
                **exact(total, np.quantile(allb, 0.025), np.quantile(allb, 0.975)), point_log=total, se_log=float(np.std(allb)), deals=int(sum(v["deals"] for v in per.values())),
                collections=per)


def deal_equal(pr, seed=SEED, reps=REPS):
    """Every deal once (the site's weighting), deals resampled: for a one-collection set such as the HIF core."""
    x = np.asarray([math.log(max(1, sb)) - math.log(max(1, sa)) for _c, _f, sa, sb, *_q in pr.values()])
    rng = np.random.default_rng(seed)
    b = x[rng.integers(len(x), size=(reps, len(x)))].mean(1)
    return dict(point=pct(x.mean()), lo=pct(np.quantile(b, 0.025)), hi=pct(np.quantile(b, 0.975)), deals=len(x),
                se_log=float(np.std(b)), **exact(x.mean(), np.quantile(b, 0.025), np.quantile(b, 0.975)))


def deal_equal_by_question(pr, seed=SEED, reps=REPS):
    """Deal-equal point with an interval that keeps the design (amendment 1, review P1): questions resampled, then
    deals within each resampled question. For C2 (8 deals a question)."""
    byq = defaultdict(list)
    for _c, _f, sa, sb, q in pr.values():
        byq[q].append(math.log(max(1, sb)) - math.log(max(1, sa)))
    arrs = [np.asarray(v, float) for _q, v in sorted(byq.items())]
    rng = np.random.default_rng(seed)
    out = np.empty(reps)
    Q = len(arrs)
    for r in range(reps):
        tot = n = 0.0
        for i in rng.integers(Q, size=Q):
            a = arrs[i]
            tot += a[rng.integers(len(a), size=len(a))].sum()
            n += len(a)
        out[r] = tot / n
    x = np.concatenate(arrs)
    return dict(point=pct(x.mean()), lo=pct(np.quantile(out, 0.025)), hi=pct(np.quantile(out, 0.975)),
                **exact(x.mean(), np.quantile(out, 0.025), np.quantile(out, 0.975)), questions=Q, deals=len(x), se_log=float(np.std(out)))


def seed_interval(pr, seed=SEED, reps=4000):
    """The registered point (E2 weighting) with an interval for new seeds of the same questions (amendment 1, review
    P1): questions and families fixed, deals resampled within each question."""
    cells = defaultdict(list)
    for c, f, sa, sb, q in pr.values():
        cells[(c, f, q)].append(math.log(max(1, sb)) - math.log(max(1, sa)))
    keys = sorted(cells)
    arrs = [np.asarray(cells[k], float) for k in keys]
    rng = np.random.default_rng(seed)

    def hier(vals):
        fam = defaultdict(list)
        for (c, f, _q), v in zip(keys, vals):
            fam[(c, f)].append(v)
        col = defaultdict(list)
        for (c, f), vs in fam.items():
            col[c].append(np.concatenate(vs).mean())
        return float(np.mean([np.mean(v) for v in col.values()]))

    total = hier(arrs)
    b = np.asarray([hier([a[rng.integers(len(a), size=len(a))] for a in arrs]) for _ in range(reps)])
    return dict(point=pct(total), lo=pct(np.quantile(b, 0.025)), hi=pct(np.quantile(b, 0.975)),
                **exact(total, np.quantile(b, 0.025), np.quantile(b, 0.975)), se_log=float(np.std(b)), questions=len(keys))


def wins(pr):
    w = sum(1 for _c, _f, sa, sb, *_q in pr.values() if sb > sa)
    l = sum(1 for _c, _f, sa, sb, *_q in pr.values() if sb < sa)
    return dict(wins=w, ties=len(pr) - w - l, losses=l)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("cmd", choices=["compare"])
    p.add_argument("rows")
    p.add_argument("--a", required=True)
    p.add_argument("--b", required=True)
    p.add_argument("--reps", type=int, default=REPS)
    p.add_argument("--deal-equal", action="store_true")
    a = p.parse_args()
    pr = pairs(read_rows(a.rows.split(",")), a.a, a.b)
    out = summarise(tree(pr), reps=a.reps)
    out.update(wins(pr))
    if a.deal_equal:
        out["deal_equal"] = deal_equal(pr, reps=a.reps)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    sys.exit(main())
