"""Estimate specialty-specific routing on training families with a fixed public policy."""
import argparse
import csv
import json
import math
import statistics
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
SIX = WORK / "gkbench-six-20261201"
sys.path.insert(0, str(WORK / "gkbench-baselines-release/algorithms"))
sys.path.insert(0, str(WORK / "gkbench-p4-20261201/bench"))

def main():
    import runner
    runner.environment()
    from gkbench.referee import Referee
    from ghl_uinet_prior import PublicPolicy
    ap=argparse.ArgumentParser()
    ap.add_argument("panel", choices=("primary", "confirm"))
    panel=ap.parse_args().panel
    panel_dir="bench" if panel=="primary" else "confirm"
    questions=json.loads((SIX / panel_dir / "panel.json").read_bytes())["questions"]
    net=PublicPolicy(threads=1)
    rows=[]
    by=defaultdict(lambda: defaultdict(list))
    for q in questions:
        spec=q["specialty"]
        doc=json.loads((runner.P3 / "questions" / (q["id"]+".json")).read_bytes())
        for slot,seed in enumerate(q["seeds"][:2]):
            ref=Referee(doc,seed)
            while not ref.finished:
                obs=ref.obs()
                assert obs['exam']['idol']==q['idol']
                p=net.probabilities(obs)
                ref.step(tuple(obs["legal"][max(range(len(p)),key=p.__getitem__)]))
            fan=json.loads((SIX / "headroom/receipts" / panel / "wall/A-fan_budget" / q["id"] / f"{slot}.json").read_bytes())
            assert fan['seed']==seed and fan['finished'] and fan['replay_verified']
            rows.append(dict(id=q["id"],family=q["family"],spec=spec,seed=seed,uinet=ref.score,fan=fan['score']))
            # log1p also retains losses to zero in the training objective.
            by[spec][q['family']].append(math.log1p(ref.score)-math.log1p(fan['score']))
    with (HERE / (panel+"-routing.csv")).open("w") as f:
        out=csv.DictWriter(f,rows[0]);out.writeheader();out.writerows(rows)
    stats={}
    for spec, fam in by.items():
        means=list(map(statistics.mean,fam.values()))
        stats[spec]=dict(families=len(means),positive=sum(x>0 for x in means),ratio=math.expm1(statistics.mean(means)))
    print(json.dumps(stats, indent=2),flush=True)
    if panel=='primary':
        used=sorted(k for k,r in stats.items() if r["positive"]>=3 and r["ratio"]>.04)
        (HERE/"routing-specs.json").write_text(json.dumps(used,indent=2)+"\n")
if __name__=="__main__":main()
