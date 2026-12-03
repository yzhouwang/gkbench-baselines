"""E1 (diagnostic): proposers' recall of the R-best move on eval-R states, 2.2 against 2.1.

    e1.py RECALL.json OUT.json

RECALL.json comes from pipeline/recall.py on the eval-R labels with models "v21" and "v22". Metrics per decision:
recall2, recall3 (a best move among the top two / three by (-p, legal tuple)), top1, regret2; also recall2 on the
decisions with three or more legal moves (two-move decisions have recall2 = 1 by construction). Statistic: mean per
family, per collection over families, then over collections (equal weight); the difference 2.2 - 2.1 with a
family-cluster bootstrap (families resampled within collection, decisions within family; 20,000 replicates, seed
20261203). Decisions whose best mean is not positive carry no ranking and are counted, not scored.
"""
import json
import sys
from collections import defaultdict

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import stats as S  # noqa: E402


def main():
    d = json.load(open(sys.argv[1]))
    rows = d["rows"]
    res = dict(decisions=len(rows), skipped_nonpositive=d.get("skipped_nonpositive"), metrics={})
    for metric, sub in (("recall2", None), ("recall3", None), ("top1", None), ("regret2", None), ("recall2", 3)):
        name = metric + (f"_n{sub}+" if sub else "")
        t = {"v21": defaultdict(lambda: defaultdict(list)), "v22": defaultdict(lambda: defaultdict(list))}
        for r in rows:
            if sub and r["n"] < sub:
                continue
            for m in ("v21", "v22"):
                t[m][r["collection"]][r["family"]].append(float(r[m][metric]))
        diff = {c: [np.asarray(t["v22"][c][f]) - np.asarray(t["v21"][c][f]) for f in sorted(fs)]
                for c, fs in sorted(t["v21"].items())}
        level = {m: float(np.mean([np.mean([np.mean(v) for v in fs.values()]) for fs in t[m].values()])) for m in t}
        rng = np.random.default_rng(S.SEED)
        boots = np.mean([S.boot_collection(fams, rng) for fams in diff.values()], axis=0)
        res["metrics"][name] = dict(v21=round(level["v21"], 4), v22=round(level["v22"], 4),
                                    diff=round(level["v22"] - level["v21"], 4),
                                    lo=round(float(np.quantile(boots, 0.025)), 4),
                                    hi=round(float(np.quantile(boots, 0.975)), 4),
                                    decisions=sum(len(v) for fs in diff.values() for v in fs))
        print(name, res["metrics"][name])
    json.dump(res, open(sys.argv[2], "w"), indent=1)


if __name__ == "__main__":
    main()
