"""Diagnostic for whether the observed root context helps beyond a different same-deck context."""
from collections import defaultdict
import json
import gzip

import numpy as np

from context_policy import HERE, STATIC, load_model
from features import hand_ids, public_features



def main():
    lookup, idols, bases, interaction, duplicate = load_model()
    labels = STATIC.parent / "labels"
    records = [json.loads(line) for line in (labels / "pairs.jsonl").open()]
    with gzip.open(labels / "screens.jsonl.gz", "rt") as fp:
        full = {r["screen"]: r["obs"] for line in fp if (r := json.loads(line))}
    screens = [full[r["screen"]] for r in records]
    groups=defaultdict(list)
    for r,o in zip(records,screens):
        if r["split"]=="dev":
            groups[r["family"]].append((r,o))
    rng=np.random.default_rng(202612022032)
    count=2000
    outcomes=np.zeros((count,len(groups)))
    original=[]
    for j,(family,rows) in enumerate(sorted(groups.items())):
        a,b=([(r[k]["id"], r[k].get("u",0)) for r,o in rows] for k in ("card_a","card_b"))
        ai,bi=([lookup[k] for k in keys] for keys in (a,b))
        contexts=np.array([public_features(o) for r,o in rows])
        hands=[hand_ids(o) for r,o in rows]
        plan={str(o["exam"].get("plan") or idols.get(o["exam"].get("idol"),0)) for r,o in rows}
        assert len(plan)==1
        base=bases[plan.pop()]
        # Column is the context; row is the original drawn/undrawn card pair and outcome.
        prices=(base[ai]-base[bi])[:,None]+(interaction[ai]-interaction[bi]) @ contexts.T
        prices+=duplicate*np.array([[int(lo[0] in h)-int(hi[0] in h) for h in hands] for lo,hi in zip(a,b)])
        truth=np.array([(r["score_a"]-r["score_b"])/r["root_scale"] for r,o in rows])
        relative_errors=(truth[:,None]-prices)**2/np.mean(truth**2)
        ix=np.arange(len(rows))
        original.append(relative_errors[ix,ix].mean())
        for i in range(count):
            outcomes[i,j]=relative_errors[ix,rng.permutation(ix)].mean()
    scrambled=outcomes.mean(axis=1)
    score=float(np.mean(original))
    result=dict(families=len(groups),permutations=count,true_context_mse=score,
                reassigned_context_mean_mse=float(scrambled.mean()),
                reassigned_mse_percentile_range=np.quantile(scrambled,[.025,.975]).tolist(),
                improvement_vs_reassigned_pct_of_zero=float(100*(scrambled.mean()-score)),
                fraction_reassignments_better=float(np.mean(scrambled<score)))
    (HERE/"shuffle-context.json").write_text(json.dumps(result,indent=2)+"\n")
    print(result)


if __name__=="__main__":
    main()
