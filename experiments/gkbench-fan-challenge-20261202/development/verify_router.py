"""Compare the dispatched policy, reference, and bank on real public screens for each specialty."""
import hashlib
import json
from pathlib import Path
import random
import sys
import time
from types import SimpleNamespace
HERE=Path(__file__).resolve().parent
WORK=HERE.parents[1]
sys.path[:0]=[str(WORK/'gkbench-p4-20261201/bench'),str(WORK/'gkbench-anomaly-confirm-20261202')]
import runner
from challenger import Challenger as Router
from proposer.challenger import Challenger as Expanded
from ghl_fan_budget import FanBudget,decision_seed,canonical_world
from gkbench.referee import Referee

def main():
    runner.environment()
    panel=json.loads((WORK/'gkbench-six-20261201/bench/panel.json').read_bytes())['questions']
    tested=[]
    for specialty in sorted({r['specialty'] for r in panel}):
        q=next(r for r in panel if r['specialty']==specialty)
        truth=Referee(json.loads((runner.P3/'questions'/f"{q['id']}.json").read_bytes()),q['seeds'][0])
        a=Router(threads=2)
        active=specialty in ('CONCENTRATION','FULL_POWER')
        b=(Expanded if active else FanBudget)(threads=2)
        steps=[]
        while len(steps)<3 and not truth.finished:
            obs=truth.obs()
            if len(obs['legal'])<=1:
                truth.step(tuple(obs['legal'][0]));continue
            source=truth.sample_world(random.Random(decision_seed(obs)^0xE5AA))
            ctx=SimpleNamespace(obs=obs,worlds=lambda n:[source.clone()] if n==1 else [],deadline=None,budget=0,record_incumbent=lambda act:None)
            if not steps:
                a.begin(ctx);b.begin(ctx);assert a.use_nomination==active
            left=a.decide(ctx);right=b.decide(ctx)
            assert left.action==right.action and left.meta==right.meta and a.bank==b.bank
            steps.append(dict(action=left.action,bank=a.bank,roots=left.meta.get('root_values')))
            truth.step(left.action)
        assert len(steps)==3
        tested.append(dict(id=q['id'],specialty=specialty,active=active,steps=steps))
    (WORK/'gkbench-anomaly-confirm-20261202/parity.json').write_text(json.dumps(tested,indent=2)+'\n')
    print([(d['specialty'],d['active'],len(d['steps'])) for d in tested])
if __name__=='__main__':main()
