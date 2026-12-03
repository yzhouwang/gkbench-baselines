"""E2's size from the power pilot (Astra plan review, P1 2; the rule is in PLAN.md §6).

    power.py POWER.jsonl.gz SPLIT.json OUT.json

The pilot swaps 2.1 for its member G3a inside FanBudget on 320 training-family deals (64 a collection). Per
collection it gives the share of deals whose two FanBudget games differ (pi_c) and the spread of the per-deal log
ratio among those deals (centred). A family effect SD (tau) is estimated from the pilot by one-way ANOVA pooled over
the collections (floored at 0) and also set to 1 % as a sensitivity. Simulated E2 data on the evaluation allocation
(families per collection from the split; N deals a collection, round-robin): a diverged deal gets
delta_c + u_f + e (e resampled from the centred pilot values of its collection, u_f ~ N(0, tau)), others 0, with
delta_c = mu / pi_c so that the collection-equal effect is mu. Each simulated set is scored with E2's own statistic
(stats.py, 1,000 bootstrap replicates here). Reported: the share of 200 sets passing S1 (point >= +1 % and lower bound
> 0) and the median interval half-width, for mu in {0, +1 %, +2 %} and N in {512, 1,024, 1,536}.
Rule: the smallest N with S1 passing in at least 80 % of the sets at mu = +2 % (with the pilot's tau); 1,536 if none.
"""
import json
import math
import sys
from collections import defaultdict

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import stats as S  # noqa: E402

SIMS, REPS = 200, 1000


def main():
    rows = S.load(sys.argv[1])
    split = json.load(open(sys.argv[2]))
    out_path = sys.argv[3]
    pi, pool, fam = {}, {}, defaultdict(lambda: defaultdict(list))
    for c in sorted({r["collection"] for r in rows}):
        rc = [r for r in rows if r["collection"] == c]
        x = [math.log(max(1, r["fan22"])) - math.log(max(1, r["fan21"])) for r in rc]
        d = [xi for xi, r in zip(x, rc) if r["first_diff"] is not None]
        pi[c] = len(d) / len(rc)
        pool[c] = np.asarray(d) - np.mean(d) if d else np.zeros(1)
        for xi, r in zip(x, rc):
            fam[c][r["family"]].append(xi)
    # pooled one-way ANOVA estimate of the between-family variance of x
    num = den = 0.0
    for c, fs in fam.items():
        groups = [np.asarray(v) for v in fs.values() if len(v) >= 2]
        if len(groups) < 2:
            continue
        k, n = len(groups), sum(len(g) for g in groups)
        grand = np.mean(np.concatenate(groups))
        msb = sum(len(g) * (g.mean() - grand) ** 2 for g in groups) / (k - 1)
        msw = sum(((g - g.mean()) ** 2).sum() for g in groups) / (n - k)
        n0 = (n - sum(len(g) ** 2 for g in groups) / n) / (k - 1)
        num += max(0.0, (msb - msw) / n0) * k
        den += k
    tau_pilot = math.sqrt(num / den) if den else 0.0
    F = {c: len(b["eval"]) for c, b in split["collections"].items()}
    res = dict(pi=pi, sd_diverged={c: float(np.std(v)) for c, v in pool.items()}, tau_pilot=tau_pilot,
               eval_families=F, sims=SIMS, reps=REPS, grid=[])
    rng = np.random.default_rng(20261203)
    S.REPS = REPS
    for tau_name, tau in (("pilot", tau_pilot), ("1%", 0.01)):
        for N in (512, 1024, 1536):
            for mu in (0.0, 0.01, 0.02):
                passes, half = 0, []
                for s in range(SIMS):
                    t = {}
                    for c in sorted(F):
                        fams = []
                        for f in range(F[c]):
                            n = len(range(f, N, F[c]))
                            div = rng.random(n) < pi[c]
                            e = rng.choice(pool[c], size=n)
                            x = np.where(div, mu / max(pi[c], 1e-9) + rng.normal(0, tau) + e, 0.0)
                            fams.append(x)
                        t[c] = fams
                    sm = S.summarise(t, seed=int(rng.integers(1 << 31)))
                    lo, hi, pt = sm["lo"], sm["hi"], sm["point"]
                    passes += int(pt >= 1.0 and lo > 0)
                    half.append((hi - lo) / 2)
                res["grid"].append(dict(tau=tau_name, N=N, mu_pct=100 * mu, s1_pass=passes / SIMS,
                                        median_half_width_pct=float(np.median(half))))
                print(res["grid"][-1], flush=True)
    ok = [g["N"] for g in res["grid"] if g["tau"] == "pilot" and g["mu_pct"] == 2.0 and g["s1_pass"] >= 0.8]
    res["chosen_N_per_collection"] = min(ok) if ok else 1536
    json.dump(res, open(out_path, "w"), indent=1)
    print("chosen N per collection", res["chosen_N_per_collection"], "tau_pilot", round(tau_pilot, 4), "pi", pi)


if __name__ == "__main__":
    main()
