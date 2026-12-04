"""transplant_read.py OUT.json [OUT2.json ...]: what the transplant probe (transplant_audit.py) measured.

Scores are in % of the decision's mean first-search score. "Luck" is the spread over search seeds with the world
fixed. The reference for "which candidate is better" at a decision is built from the other seeds only: for every
world and candidate the best score any of those seeds reached (own search or replayed line), summed over worlds; a
rule that used seed s is judged by the seeds it did not use.
"""
import itertools
import json
import sys

import numpy as np


def arr(x, fill):
    a = np.array([[[np.nan if v is None else v for v in ws] for ws in rs] for rs in x], dtype=float)
    return np.where(np.isnan(a), fill, a)


def main():
    rows, seeds, fallbacks = [], None, 0
    for f in sys.argv[1:]:
        d = json.load(open(f))
        rows += d["rows"]
        seeds = d["seeds"]
        fallbacks += d["fallbacks"]
    print(f"{len(rows)} ordinary decisions of {len({r['unit'] for r in rows})} deals, {seeds} seeds; seed 0 reproduces the game's sums in "
          f"{sum(r['frozen_seed_reproduces'] for r in rows)} of {len(rows)}; search fallbacks {fallbacks}; "
          f"paths that did not replay to their score {sum(r['bad_paths'] for r in rows)}; the player's transplant call "
          f"gives the probe's reconciled scores in {sum(r.get('player_call_reproduces', False) for r in rows)} of {len(rows)}")
    S = seeds
    acc = {k: [] for k in ("own", "transplant", "best of two searches")}
    reg = {k: [] for k in acc}
    luck = {k: [] for k in ("own", "transplant", "best of two searches", "r0", "r1")}
    world = {k: [] for k in ("own", "transplant", "r0", "r1")}
    rho = {k: [] for k in ("own", "transplant", "r0", "r1")}
    lvl, better, flips, dis, zabs = [], [], {"r0": [], "r1": []}, [], {"r0": [], "r1": []}
    sec = np.zeros(3)
    mech = np.zeros(4)
    kinds = {}
    decs = []
    for r in rows:
        own = np.array(r["own"], dtype=float)                     # [seed][root][world]
        t1, t2 = arr(r["t1"], own), arr(r["t2"], own)
        T = np.maximum(own, np.maximum(t1, t2))
        r0, r1 = np.array(r["r0"], dtype=float), np.array(r["r1"], dtype=float)
        m = own.mean()
        n = own.shape[2]
        sec += [r["sec"]["search"], r["sec"]["replay"], r["sec"]["recon"]]
        mech += [r["replays"], r["used"], r["skipped"], r["added"]]
        better.append([(t1 > own).mean(), (t2 > own).mean(), (T > own).mean(), ((T - own) / m).mean(),
                       ((T - own)[T > own] / m).mean() if (T > own).any() else 0.0])
        lvl.append([own.mean() / m, T.mean() / m, r0.mean() / m, r1.mean() / m])
        est = {"own": own, "transplant": T, "r0": r0, "r1": r1}
        for k, v in est.items():
            d = (v[:, 0, :] - v[:, 1, :]) / m                      # [seed][world]
            luck[k].append(d.var(axis=0, ddof=1).mean())           # over seeds, world fixed
            world[k].append(d.var(axis=1, ddof=1).mean())          # over worlds, seed fixed
            a, b = v[:, 0, :] / m, v[:, 1, :] / m
            a, b = a - a.mean(axis=0), b - b.mean(axis=0)
            den = np.sqrt((a * a).sum() * (b * b).sum())
            rho[k].append(((a * b).sum() / den) if den > 0 else np.nan)
        # best of two searches (seed pairs)
        if S >= 4:
            pairs = [((0, 1), (2, 3)), ((0, 2), (1, 3)), ((0, 3), (1, 2))]
            v2 = []
            for p, q in pairs:
                dp = (np.maximum(own[p[0]], own[p[1]])[0] - np.maximum(own[p[0]], own[p[1]])[1]) / m
                dq = (np.maximum(own[q[0]], own[q[1]])[0] - np.maximum(own[q[0]], own[q[1]])[1]) / m
                v2.append(((dp - dq) ** 2 / 2).mean())
            luck["best of two searches"].append(float(np.mean(v2)))
        # which candidate is better, judged by the seeds a rule did not use
        for s in range(S):
            others = [x for x in range(S) if x != s]
            ref = T[others].max(axis=0).sum(axis=1)                # [root]
            want = int(np.argmax(ref))
            if ref[0] == ref[1]:
                continue
            for k, v in (("own", own), ("transplant", T)):
                got = int(np.argmax(v[s].sum(axis=1)))
                acc[k].append(got == want)
                reg[k].append((ref[want] - ref[got]) / (n * m))
        if S >= 4:
            for p in itertools.combinations(range(S), 2):
                others = [x for x in range(S) if x not in p]
                ref = T[others].max(axis=0).sum(axis=1)
                if ref[0] == ref[1]:
                    continue
                want = int(np.argmax(ref))
                got = int(np.argmax(np.maximum(own[p[0]], own[p[1]]).sum(axis=1)))
                acc["best of two searches"].append(got == want)
                reg["best of two searches"].append((ref[want] - ref[got]) / (n * m))
        # reconciled sums: flips between seeds, and the two pipelines against each other
        for k, v in (("r0", r0), ("r1", r1)):
            D = (v[:, 0, :] - v[:, 1, :]).sum(axis=1)
            for a, b in itertools.combinations(range(S), 2):
                if D[a] != 0 and D[b] != 0:
                    flips[k].append(np.sign(D[a]) != np.sign(D[b]))
            d = (v[:, 0, :] - v[:, 1, :])
            se = d.std(axis=1, ddof=1) / np.sqrt(n)
            zabs[k] += list(np.abs(d.mean(axis=1)) / np.where(se > 0, se, np.nan))
        D0 = (r0[:, 0, :] - r0[:, 1, :]).sum(axis=1)
        D1 = (r1[:, 0, :] - r1[:, 1, :]).sum(axis=1)
        dis += list(np.sign(D0) != np.sign(D1))
        k = tuple(sorted(a[0] for a in r["roots"]))
        kinds.setdefault(k, []).append((luck["r0"][-1], luck["r1"][-1]))
        # the comparison the player makes: the mean difference over the worlds. Its luck (variance over seeds), and
        # each pipeline's choice at a seed judged by the other seeds' mean sums under either pipeline
        rec = dict(unit=r["unit"], worlds=n)
        for kk, v in (("r0", r0), ("r1", r1)):
            D = ((v[:, 0, :] - v[:, 1, :]) / m).mean(axis=1)       # [seed]
            rec["luck_" + kk] = float(D.var(ddof=1))
            rec["own_" + kk] = max(0.0, world[kk][-1] - luck[kk][-1]) / n
            rec["abs_" + kk] = float(abs(D.mean()))
        for ref_name, ref_v in (("r0", r0), ("r1", r1)):
            for kk, v in (("r0", r0), ("r1", r1)):
                lost = []
                for sd in range(S):
                    others = [x for x in range(S) if x != sd]
                    ref = ref_v[others].sum(axis=2).mean(axis=0) / (n * m)      # [root]
                    got = int(np.argmax(v[sd].sum(axis=1)))
                    lost.append(float(ref.max() - ref[got]))
                rec[f"lost_{kk}_by_{ref_name}"] = float(np.mean(lost))
        decs.append(rec)
    pct = lambda x: 100 * float(np.sqrt(np.mean(x)))               # noqa: E731
    b = np.array(better)
    lv = np.array(lvl).mean(axis=0)
    print(f"\nreplays: {int(mech[0])}; of a line's moves {mech[1] / (mech[1] + mech[2]):.3f} were played and {mech[2] / (mech[1] + mech[2]):.3f} skipped; "
          f"moves added at the end {mech[3] / mech[0]:.2f} a replay")
    nl = sum(r.get("lines", 0) for r in rows)
    if nl:
        print(f"lines found under one candidate that play the other candidate later in the same turn: "
              f"{sum(r['plays_other_same_turn'] for r in rows) / nl:.3f} (as their very next move {sum(r['plays_other_next'] for r in rows) / nl:.3f}), "
              f"by the cards' identity, {nl} lines")
    print(f"a replayed line beats the world's own line: other's line as is {b[:, 0].mean():.3f}, with the other's first move in front {b[:, 1].mean():.3f}, "
          f"either {b[:, 2].mean():.3f}; mean gain where it does {100 * b[:, 4].mean():.2f} %, over all world-actions {100 * b[:, 3].mean():.2f} %")
    print(f"mean level (own first search = 1): with transplant {lv[1] / lv[0]:.4f}; reconciled {lv[2] / lv[0]:.4f}; reconciled from the better lines {lv[3] / lv[0]:.4f}")
    print(f"CPU seconds a decision and seed: first searches {sec[0] / len(rows) / S:.2f}, replays {sec[1] / len(rows) / S:.2f}, the two reconcilings {sec[2] / len(rows) / S:.2f}")
    print("\nthe difference between the two candidates in one world (sd, % of score)")
    print(f"{'':34s} {'luck (over seeds)':>18s} {'over worlds, one seed':>22s} {'luck share':>11s} {'luck correlation':>17s}")
    for k, name in (("own", "first searches"), ("transplant", "first searches + transplant"), ("r0", "reconciled (the player today)"),
                    ("r1", "reconciled from the better lines")):
        print(f"{name:34s} {pct(luck[k]):18.2f} {pct(world[k]):22.2f} {np.mean(luck[k]) / np.mean(world[k]):11.2f} {np.nanmean(rho[k]):17.3f}")
    if luck["best of two searches"]:
        print(f"{'best of two searches a world':34s} {pct(luck['best of two searches']):18.2f}")
    print(f"luck variance, transplant / own: first searches {np.mean(luck['transplant']) / np.mean(luck['own']):.3f}; reconciled {np.mean(luck['r1']) / np.mean(luck['r0']):.3f}"
          f"; all variance over worlds: first searches {np.mean(world['transplant']) / np.mean(world['own']):.3f}; reconciled {np.mean(world['r1']) / np.mean(world['r0']):.3f}")
    print("\nfirst searches: the candidate with the larger sum over the worlds, against the reference from the unused seeds")
    for k in acc:
        if acc[k]:
            print(f"  {k:24s} agrees {np.mean(acc[k]):.3f}   lost against the reference {100 * np.mean(reg[k]):.3f} % of score a decision   (n {len(acc[k])})")
    print("\nreconciled sums (what the player compares)")
    for k, name in (("r0", "today"), ("r1", "from the better lines")):
        z = np.array(zabs[k])
        print(f"  {name:22s} another seed changes the choice {np.mean(flips[k]):.3f} (n {len(flips[k])});  median |z| {np.nanmedian(z):.2f}, |z| < 1 in {np.nanmean(z < 1):.3f}")
    print(f"  the two pipelines choose differently at the same seed in {np.mean(dis):.3f}")
    # decision level, with intervals from resampling deals
    rng = np.random.default_rng(20261204)
    units = sorted({d["unit"] for d in decs})
    by = {u: [d for d in decs if d["unit"] == u] for u in units}

    def stat(g):
        mm = lambda k: float(np.mean([d[k] for d in g]))           # noqa: E731
        l0, l1, o0, o1 = mm("luck_r0"), mm("luck_r1"), mm("own_r0"), mm("own_r1")
        return (l1 / l0, (l1 + o1) / (l0 + o0), l0 / (l0 + o0), l1 / (l1 + o1),
                100 * mm("lost_r0_by_r0"), 100 * mm("lost_r1_by_r0"), 100 * mm("lost_r0_by_r1"), 100 * mm("lost_r1_by_r1"),
                100 * (mm("lost_r1_by_r0") - mm("lost_r0_by_r0")), 100 * (mm("lost_r1_by_r1") - mm("lost_r0_by_r1")))

    pt = stat(decs)
    bs = np.array([stat([d for i in rng.integers(len(units), size=len(units)) for d in by[units[i]]]) for _ in range(4000)])
    lo, hi = np.quantile(bs, 0.025, axis=0), np.quantile(bs, 0.975, axis=0)
    names = ("luck variance of the decision's mean difference, better lines / today",
             "all variance of the decision's mean difference (luck + worlds), better lines / today",
             "luck's share of that variance, today", "luck's share of that variance, from the better lines",
             "lost a decision, today's pipeline, judged by today's sums at the other seeds (% of score)",
             "lost a decision, better lines, judged the same way",
             "lost a decision, today's pipeline, judged by the better lines' sums at the other seeds",
             "lost a decision, better lines, judged the same way",
             "difference (better lines - today), judged by today's sums",
             "difference (better lines - today), judged by the better lines' sums")
    print(f"\nthe decision's own comparison ({len(decs)} decisions of {len(units)} deals; intervals by resampling deals)")
    for nm, a, b, c in zip(names, pt, lo, hi):
        print(f"  {nm}: {a:.3f} [{b:.3f}, {c:.3f}]")
    print("\nluck variance of the reconciled difference by the kinds of the two candidates (r1 / r0)")
    for k, v in sorted(kinds.items()):
        v = np.array(v)
        print(f"  {'/'.join(k):12s} decisions {len(v):4d}   {v[:, 1].mean() / v[:, 0].mean():.3f}")


if __name__ == "__main__":
    main()
