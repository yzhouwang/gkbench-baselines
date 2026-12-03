"""The local HIF core round (HIFCORE.md): four arms on the same practice deals, compared pairwise.

    hifcore_stats.py MERGED.jsonl.gz OUT.json

Arms per deal (pipeline/play_eval.py): fan21, fan22 (frozen FanBudget with the 2.1 / 2.2 proposer), greedy21,
greedy22 (each network alone). Comparisons B against A, per deal x = log max(1, B) - log max(1, A):
  - greedy22 vs greedy21: 2.2 alone against 2.1 alone;
  - fan22 vs fan21: the proposer swap inside FanBudget;
  - fan22 vs greedy22 and fan21 vs greedy21: what FanBudget's search adds on top of each network.
Two statistics, both as exp(.) - 1:
  - family-equal (the plan's E2 statistic, one collection): mean within family, then over families; interval from
    eval/stats.py's two-stage bootstrap (families, then deals within each; 20,000 replicates, seed 20261203);
  - deal-equal (the site's weighting: every slot counts once): the mean of x over deals; interval from a deal
    bootstrap (20,000 replicates, same seed). On the same slots, the site's geometric share of the upper bound of
    B equals A's share times this ratio, which is how the projections below are made.
Projection (labelled as such; practice deals, not the site's hidden ones): the 12-02 site shares on the HIF core,
UINet 2.1 alone 0.438 and FanBudget(2.1) 0.516, times the deal-equal ratio of 2.2's arm against 2.1's.
Also: mean raw score per arm, deal wins/ties/losses, FanBudget's CPU ratio, refused deals (none expected).
"""
import gzip
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stats as S  # noqa: E402

SITE = {"greedy21": 0.438, "fan21": 0.516}
PAIRS = [("greedy21", "greedy22"), ("fan21", "fan22"), ("greedy22", "fan22"), ("greedy21", "fan21")]


def pct(v):
    return round(100 * (math.exp(v) - 1), 2)


def main():
    rows = [json.loads(line) for line in gzip.open(sys.argv[1], "rt") if line.strip()]
    out = dict(deals=len(rows), families=len({r["family"] for r in rows}), questions=len({r["question"] for r in rows}),
               mean_score={a: round(float(np.mean([r[a] for r in rows])), 1)
                           for a in ("greedy21", "greedy22", "fan21", "fan22")},
               comparisons={})
    for a, b in PAIRS:
        t = S.tree(rows, a, b)
        fams = t["hif"]
        rng = np.random.default_rng(S.SEED)
        boot = S.boot_collection(fams, rng)
        x = np.asarray([math.log(max(1, r[b])) - math.log(max(1, r[a])) for r in rows])
        rng2 = np.random.default_rng(S.SEED)
        dboot = np.asarray([x[rng2.integers(len(x), size=len(x))].mean() for _ in range(S.REPS)])
        out["comparisons"][f"{b} vs {a}"] = dict(
            family_equal=dict(point=pct(S.point(fams)), lo=pct(np.percentile(boot, 2.5)), hi=pct(np.percentile(boot, 97.5))),
            deal_equal=dict(point=pct(x.mean()), lo=pct(np.percentile(dboot, 2.5)), hi=pct(np.percentile(dboot, 97.5))),
            wins=int((x > 0).sum()), ties=int((x == 0).sum()), losses=int((x < 0).sum()))
    proj = {}
    for a, b in (("greedy21", "greedy22"), ("fan21", "fan22")):
        d = out["comparisons"][f"{b} vs {a}"]["deal_equal"]
        proj[b] = dict(site_share_of_21_arm=SITE[a], projected=round(SITE[a] * (1 + d["point"] / 100), 3),
                       range=[round(SITE[a] * (1 + d["lo"] / 100), 3), round(SITE[a] * (1 + d["hi"] / 100), 3)])
    out["projection_to_site_share"] = proj
    out["fan_cpu_ratio_22_over_21"] = round(sum(r["cpu_fan22"] for r in rows) / sum(r["cpu_fan21"] for r in rows), 4)
    Path(sys.argv[2]).write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
