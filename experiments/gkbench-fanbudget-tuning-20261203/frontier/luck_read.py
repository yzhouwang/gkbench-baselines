"""luck_read.py OUT.json: the luck audit's variance parts (frontier/luck_audit.py).

For an audited decision: v[s][m][w], the reconciled score of move m in world w under search seed s (s = 0 is the
game's own seed). In units of the decision's mean score:
  luck of one move in one world   variance over seeds of v[.][m][w]
  luck of the difference          variance over seeds of v[.][0][w] - v[.][1][w]
  all of the difference's noise   variance over worlds of v[s][0][.] - v[s][1][.] at one seed
  the worlds' own part            the second minus the first... (all noise minus luck), floored at 0
and the correlation over seeds between the two moves' scores in the same world: if the kernel's luck were shared by
the candidates it would cancel in the difference; at 0 it adds twice."""
import json
import statistics
import sys

import numpy as np

doc = json.load(open(sys.argv[1]))
rows = doc["rows"]
print(f"audited decisions {len(rows)}; seeds a decision {doc['seeds'] + 1}; fallbacks {doc['fallbacks']}; "
      f"the game's own seed reproduces the decision's sums in {sum(r['frozen_seed_reproduces'] for r in rows)} of {len(rows)}")
out = []
for r in rows:
    v = np.array(r["vecs"], dtype=float)                # seeds x moves x worlds
    if v.shape[1] != 2:
        continue
    scale = v.mean()
    v = v / scale
    S, _M, W = v.shape
    d = v[:, 0, :] - v[:, 1, :]                         # seeds x worlds
    luck_move = v.var(axis=0, ddof=1).mean()            # one move, one world, over seeds
    luck_diff = d.var(axis=0, ddof=1).mean()
    all_diff = d.var(axis=1, ddof=1).mean()             # over worlds, one seed
    world_move = v.var(axis=2, ddof=1).mean()           # one move over worlds, one seed (luck + world)
    a = v[:, 0, :] - v[:, 0, :].mean(axis=0)
    b = v[:, 1, :] - v[:, 1, :].mean(axis=0)
    den = np.sqrt((a * a).sum() * (b * b).sum())
    corr = float((a * b).sum() / den) if den > 0 else float("nan")
    sums = d.sum(axis=1)                                # each seed's verdict
    flips = float(np.mean(np.sign(sums[1:]) != np.sign(sums[0])))
    # pairs of worlds (2i, 2i+1): correlation of the seed-mean difference inside a pair
    dm = d.mean(axis=0)
    # the comparison the decision makes is between the sums over worlds: D_s = mean over worlds of d[s][.]
    luck_mean = float(d.mean(axis=1).var(ddof=1))       # the luck of the decision's mean difference, over seeds
    out.append(dict(luck_mean=luck_mean, worlds=W, unit=r["unit"],
                    luck_move=luck_move, luck_diff=luck_diff, all_diff=all_diff, world_move=world_move, corr=corr,
                    flips=flips, pile=r["pile"], z=abs(float(sums[0])) / max(1e-12, float(d[0].std(ddof=1)) * W ** 0.5),
                    mean_abs=abs(float(dm.mean())), collection=r["collection"]))


def show(name, g):
    if not g:
        return
    m = lambda k: statistics.fmean(x[k] for x in g if x[k] == x[k])      # noqa: E731
    lm, ld, ad, wm = m("luck_move"), m("luck_diff"), m("all_diff"), m("world_move")
    print(f"{name:22s} n {len(g):4d} | sd of one move over seeds {100 * lm ** 0.5:5.2f} % (over worlds {100 * wm ** 0.5:5.2f} %) | "
          f"difference: luck sd {100 * ld ** 0.5:5.2f} %, all noise sd {100 * ad ** 0.5:5.2f} %, luck's share of its variance {ld / ad:5.2f} | "
          f"luck correlation between the two moves {m('corr'):+.3f} | another seed flips the choice {m('flips'):.3f}")


show("all", out)
for lo, hi in ((0, 1), (2, 5), (6, 99)):
    show(f"pile {lo}-{hi}", [x for x in out if lo <= x["pile"] <= hi])
for c in sorted({x["collection"] for x in out}):
    show(c, [x for x in out if x["collection"] == c])
show("close calls (|z| < 1)", [x for x in out if x["z"] < 1])
show("clear calls (|z| >= 2)", [x for x in out if x["z"] >= 2])


# Review pass 1, P1-7: the figures above are for one world's difference. The decision compares sums over its worlds,
# and the reconciliation couples worlds, so the luck of the mean difference is measured directly (variance over
# seeds of the mean over worlds) and set against the worlds' own part, (all noise - luck) / worlds. Uncertainty:
# deals resampled (the audited decisions of one deal stay together).
rng = np.random.default_rng(20261204)
units = sorted({x["unit"] for x in out})
by = {u: [x for x in out if x["unit"] == u] for u in units}


def parts(g):
    m = lambda k: float(np.mean([x[k] for x in g]))     # noqa: E731
    ld, ad, lm, W = m("luck_diff"), m("all_diff"), m("luck_mean"), g[0]["worlds"]
    own = max(0.0, ad - ld) / W                         # the worlds' own part of the mean difference's variance
    return ld / ad, lm * W / ld, lm / (own + lm), lm ** 0.5, (own + lm) ** 0.5


pt = parts(out)
bs = np.array([parts([x for i in rng.integers(len(units), size=len(units)) for x in by[units[i]]]) for _ in range(4000)])
lo, hi = np.quantile(bs, 0.025, axis=0), np.quantile(bs, 0.975, axis=0)
n_search = len(out) * doc["seeds"] * 2 * out[0]["worlds"]
print(f"\n{len(out)} decisions of {len(units)} deals; intervals from resampling deals. Offset-seed first searches about {n_search}; "
      f"{doc['fallbacks']} of the searches under an offset seed failed and were repeated with the game's own seed")
print(f"luck's share of the variance of one world's difference: {pt[0]:.2f} [{lo[0]:.2f}, {hi[0]:.2f}]")
print(f"luck of the mean difference over {out[0]['worlds']} worlds, times the worlds, over the luck of one world's difference: "
      f"{pt[1]:.2f} [{lo[1]:.2f}, {hi[1]:.2f}]  (1 if the worlds' luck were independent; above 1, the reconciliation couples it)")
print(f"luck's share of the variance of the decision's mean difference: {pt[2]:.2f} [{lo[2]:.2f}, {hi[2]:.2f}]")
print(f"sd of the decision's mean difference: luck alone {100 * pt[3]:.2f} % [{100 * lo[3]:.2f}, {100 * hi[3]:.2f}], "
      f"luck and worlds {100 * pt[4]:.2f} % [{100 * lo[4]:.2f}, {100 * hi[4]:.2f}] of the mean score")
