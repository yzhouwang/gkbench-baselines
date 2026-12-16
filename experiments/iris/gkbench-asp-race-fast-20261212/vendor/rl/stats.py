"""Paired comparison of two arms on the same deals (PLAN.md section 1).

    python3 rl/stats.py --dir LEDGERS --panel dev-hif --new pro --base ens [--kmin 0] [--kmax 4] [--by set|part]
                        [--new-dir OTHER_LEDGERS]

For every group: the deals both arms played; each arm's zeros, refusals and arithmetic mean; the paired gain
exp(mean(log new - log base)) - 1 over deals where both scores are positive, with two 95 % intervals (10,000
bootstrap resamples, fixed seed): deals resampled within each question (the board's fixed roster), and whole families
resampled (new families); and the same gain on all played deals with scores floored at 100.
"""
from __future__ import annotations

import argparse
import glob
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

FLOOR = 100
B = 10000


def load(directory, panel, arm, kmin=0, kmax=None):
    rows, torn = {}, 0
    for f in sorted(glob.glob(str(Path(directory) / f"{panel}.{arm}.*of*.jsonl"))):
        lines = open(f).read().splitlines()
        for i, line in enumerate(lines):
            try:
                r = json.loads(line)
            except Exception:
                if i != len(lines) - 1:                         # only a torn last line (a killed writer) is skipped
                    raise ValueError(f"damaged row {i + 1} of {f}")
                torn += 1
                continue
            if r["k"] >= kmin and (kmax is None or r["k"] < kmax):
                old = rows.get(r["key"])
                if old is not None and (old["seed"], old["status"], old.get("score")) != \
                        (r["seed"], r["status"], r.get("score")):
                    raise ValueError(f"two different rows for {r['key']} in {directory} ({panel}.{arm})")
                rows[r["key"]] = r
    if torn:
        print(f"note: {torn} torn last line(s) skipped in {panel}.{arm}")
    return rows


def boot_within(d, q, rng):
    """Resample deals within each question; questions fixed. D, Q: per-deal values and their questions."""
    by = defaultdict(list)
    for x, k in zip(d, q):
        by[k].append(x)
    tot = np.zeros(B)
    for xs in by.values():
        xs = np.asarray(xs)
        tot += xs[rng.integers(0, len(xs), size=(B, len(xs)))].sum(1)
    return tot / len(d)


def boot_family(d, fam, rng):
    by = defaultdict(list)
    for x, k in zip(d, fam):
        by[k].append(x)
    s = np.asarray([sum(v) for v in by.values()])
    n = np.asarray([len(v) for v in by.values()])
    idx = rng.integers(0, len(s), size=(B, len(s)))
    return s[idx].sum(1) / n[idx].sum(1)


def pct(x):
    return 100.0 * (math.exp(x) - 1.0)


def compare(new, base, seed=20261208):
    keys = sorted(set(new) & set(base))
    both = [(new[k], base[k]) for k in keys]
    for a, b in both:
        if a["seed"] != b["seed"] or a["question"] != b["question"]:
            raise ValueError(f"the arms disagree on the deal of {a['key']}")
    played = [(a, b) for a, b in both if a["status"] == "ok" and b["status"] == "ok"]
    out = dict(deals=len(keys), played=len(played),
               refused_new=sum(a["status"] != "ok" for a, _ in both), refused_base=sum(b["status"] != "ok" for _, b in both),
               zero_new=sum(a["score"] <= 0 for a, _ in played), zero_base=sum(b["score"] <= 0 for _, b in played))
    if not played:
        return out
    out["mean_new"] = round(float(np.mean([a["score"] for a, _ in played])))
    out["mean_base"] = round(float(np.mean([b["score"] for _, b in played])))
    pos = [(a, b) for a, b in played if a["score"] > 0 and b["score"] > 0]
    d = np.asarray([math.log(a["score"]) - math.log(b["score"]) for a, b in pos])
    q = [a["question"] for a, _ in pos]
    fam = [a["family"] for a, _ in pos]
    rng = np.random.default_rng(seed)
    w = np.percentile(boot_within(d, q, rng), [2.5, 97.5])
    f = np.percentile(boot_family(d, fam, rng), [2.5, 97.5])
    df = np.asarray([math.log(max(a["score"], FLOOR)) - math.log(max(b["score"], FLOOR)) for a, b in played])
    out.update(pairs=len(pos), gain=round(pct(d.mean()), 2), sd=round(float(d.std(ddof=1)), 3),
               ci_deals=[round(pct(w[0]), 2), round(pct(w[1]), 2)], ci_families=[round(pct(f[0]), 2), round(pct(f[1]), 2)],
               gain_floored=round(pct(df.mean()), 2), questions=len(set(q)), families=len(set(fam)),
               same=sum(a["score"] == b["score"] for a, b in played))
    return out


def table(new, base, by=None):
    groups = {"all": (new, base)}
    if by:
        names = sorted({r[by] for r in new.values()})
        for g in names:
            groups[g] = ({k: r for k, r in new.items() if r[by] == g}, {k: r for k, r in base.items() if r[by] == g})
    return {g: compare(a, b) for g, (a, b) in groups.items()}


def fmt(name, c):
    if "gain" not in c:
        return f"| {name} | {c['deals']} | {c.get('played', 0)} | | | | | | | |"
    return (f"| {name} | {c['played']} | {c['gain']:+.2f} % | {c['ci_deals'][0]:+.2f} to {c['ci_deals'][1]:+.2f} | "
            f"{c['ci_families'][0]:+.2f} to {c['ci_families'][1]:+.2f} | {c['gain_floored']:+.2f} % | "
            f"{c['mean_new']:,} / {c['mean_base']:,} | {c['zero_new']} / {c['zero_base']} | "
            f"{c['refused_new']} / {c['refused_base']} | {c['sd']} |")


HEAD = ("| Group | Deals played by both | Paired gain | 95 % (deals within question) | 95 % (families) | "
        "All deals, floored | Mean score, new / base | Zeros | Refused | SD of the log ratio |\n|---|---|---|---|---|---|---|---|---|---|")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dir", required=True)
    p.add_argument("--new-dir", default=None)
    p.add_argument("--panel", required=True)
    p.add_argument("--new", required=True)
    p.add_argument("--base", required=True)
    p.add_argument("--kmin", type=int, default=0)
    p.add_argument("--kmax", type=int, default=None)
    p.add_argument("--by", default=None)
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    new = load(a.new_dir or a.dir, a.panel, a.new, a.kmin, a.kmax)
    base = load(a.dir, a.panel, a.base, a.kmin, a.kmax)
    t = table(new, base, a.by)
    if a.json:
        print(json.dumps(t))
        return
    print(f"**{a.new} against {a.base} on {a.panel}**" + (f" (k {a.kmin}..{a.kmax - 1})" if a.kmax else ""))
    print(HEAD)
    for g, c in t.items():
        print(fmt(g, c))


if __name__ == "__main__":
    main()
