"""Cluster-bootstrap held-out sign prediction; zero terminal differences have no sign."""
from collections import defaultdict
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def main():
    prices=json.loads((HERE/"draw-model.json").read_bytes())
    dev=set(json.loads((HERE.parent/"labels/manifest.json").read_bytes())["dev_families"])
    by_game=defaultdict(lambda:np.zeros(3))
    old=json.loads((HERE.parents[1]/"gkbench-information-penalty-20261202/value/model.json").read_bytes())["weights"]
    def diff(table,row):
        values=[table[row[k]["id"]][str(row[k]["u"])] for k in ("card_a","card_b")]
        return values[0] - values[1]
    for line in (HERE.parent/"labels/pairs.jsonl").open():
        row=json.loads(line)
        if row["family"] not in dev:
            continue
        counts=by_game[row["family"],row["seed"]]
        target=row["score_a"]-row["score_b"]
        if not target:
            continue
        exam=row["exam"]
        level=str(exam.get("plan") or prices["public_idol_plans"].get(exam.get("idol"),0))
        table=prices["tables"].get(level,prices["tables"]["all"])
        for i,model in enumerate((table,old)):
            prediction=diff(model,row)
            counts[i]+=.5 if prediction==0 else float(target*prediction>0)
        counts[2]+=1
    rng=np.random.default_rng(73039)
    fams=sorted(dev)
    roots=rng.integers(len(fams),size=(20000,len(fams)))
    sums=np.zeros((len(roots),2))
    points=np.zeros(2)
    total=0
    for i,f in enumerate(fams):
        a=np.stack([v for (family,seed),v in by_game.items() if family==f])
        wins1,wins2,count=a.sum(axis=0)
        total+=int(count)
        points+=np.array([wins1,wins2])/count
        reps=np.where(roots==i)[0]
        draws=rng.integers(len(a),size=(len(reps),len(a)))
        boot=a[draws].sum(axis=1)
        assert np.all(boot[:,2]>0)
        np.add.at(sums,reps,boot[:,:2]/boot[:,2,None])
    sums=100*sums/len(fams)
    point=100*points/len(fams)
    report=dict(nonzero_contrasts=total,heldout_natural_games=len(by_game),family_weighted_accuracy_pct=point[0],
                accuracy_ci_pct=np.quantile(sums[:,0],[.025,.975]).tolist(),
                old_difference_percentage_points=point[0]-point[1],
                old_difference_ci_points=np.quantile(sums[:,0]-sums[:,1],[.025,.975]).tolist())
    (HERE/"direction.json").write_text(json.dumps(report,indent=2)+"\n")
    print(report)


if __name__=="__main__":
    main()
