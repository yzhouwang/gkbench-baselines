from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
import json
import math
import multiprocessing as mp
from pathlib import Path
import random
import sys
HERE=Path(__file__).resolve().parent
WORK=HERE.parents[1]
sys.path.insert(0,str(WORK/'gkbench-p4-20261201/bench'))
import runner
from successor import canonical_world,decision_seed,features
from ghl_uinet_prior import PublicPolicy
from gkbench.referee import Referee
from functools import lru_cache

@lru_cache(maxsize=1)
def model():
    runner.environment()
    return PublicPolicy(threads=1)

def one(job):
    panel,q,slot,targets=job
    outfile=HERE/'rows'/panel/q['id']/f'{slot}.json'
    if outfile.exists():return
    orig=WORK/'gkbench-six-20261201/headroom/receipts'/panel/'wall/A-fan_budget'/q['id']/f'{slot}.json'
    r=json.loads(orig.read_bytes())
    net=model()
    ref=Referee(json.loads((runner.P3/'questions'/f"{q['id']}.json").read_bytes()),r['seed'])
    result=[]
    for i,m in enumerate(r['moves']):
        a=tuple(m['action'])
        if i in targets and a in targets[i] and len(targets[i])>1:
            meta=m['metrics'];leg={tuple(action) for action,v in meta.get('root_values',[])}
            if len(leg.intersection(targets[i]))>=2 and a in leg:
                obs=ref.obs()
                rng=random.Random(f"successor-develop/{q['id']}/{i}/{slot}")
                world=canonical_world(ref.sample_world(rng),decision_seed(obs))
                feat=features(net,obs,world,meta,a)
                for b,x in feat.items():
                    if b in targets[i]:
                        result.append(dict(index=i,base=a,alt=b,features=x,delta=targets[i][b]-targets[i][a]))
        ref.step(a)
    assert ref.finished and ref.score==r['score']
    outfile.parent.mkdir(exist_ok=True,parents=True)
    outfile.write_text(json.dumps(result))
    return len(result)
def jobs():
    measured=defaultdict(lambda:defaultdict(lambda:defaultdict(list)))
    with (WORK/'gkbench-six-20261201/fairjudge/judged-rows.csv').open() as f:
        for r in csv.DictReader(f):
            panel,qid,slot,index=r['key'].split('/')
            measured[panel,qid,int(slot)][int(index)][tuple(json.loads(r['candidate']))].append(float(r['ln_score']))
    for panel,path in [('primary','bench'),('confirm','confirm')]:
        qset=json.loads((WORK/f'gkbench-six-20261201/{path}/panel.json').read_bytes())['questions']
        for q in qset:
            for slot in range(2):
                t=measured[panel,q['id'],slot]
                yield panel,q,slot,{i:{a:sum(v)/len(v) for a,v in g.items()} for i,g in t.items()}
if __name__=='__main__':
    with ProcessPoolExecutor(2,mp_context=mp.get_context('spawn')) as pool:
        for n in pool.map(one,jobs()):print(n,flush=True)
