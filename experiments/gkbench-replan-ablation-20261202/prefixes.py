"""Stop at the first publicly eligible setup on each preselected natural deal."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path
import random
import sys
import time
from types import SimpleNamespace
HERE=Path(__file__).resolve().parent
WORK=HERE.parent
for d in ('gkbench-p4-20261201/reveal','gkbench-public-continuation-20261202/planner/setup','gkbench-baselines-release/algorithms','gkbench-p4-20261201/bench'):
    sys.path.insert(0,str(WORK/d))
import runner
def read(p):return json.loads(p.read_bytes())
def write(p,d):
    p.parent.mkdir(exist_ok=True,parents=True)
    tmp=p.with_name(p.name+f'.{os.getpid()}.part')
    tmp.write_text(json.dumps(d,sort_keys=True,ensure_ascii=False)+'\n')
    tmp.replace(p)
@lru_cache(maxsize=1)
def policy():
    runner.environment()
    from ghl_fan_budget import FanBudget
    return FanBudget(threads=2)
def one(job):
    from gkbench.referee import Referee
    from setup_cases import candidates
    from ghl_p3 import decision_seed
    q,slot,threshold=job
    key=f"{q['id']}-{slot}";out=HERE/'cases'/f'{key}.json'
    if out.exists():return key
    algo=policy()
    config=runner.P3/'questions'/f"{q['id']}.json"
    assert runner.sha(config)==q['sha256']
    ref=Referee(read(config),q['seeds'][slot])
    prefix=[];nonforced=0;casesoft=0
    case=dict(key=key,id=q['id'],seed=q['seeds'][slot],slot=slot,family=q['family'],specialty=q['specialty'],collection=q['collection'],
              sha256=q['sha256'],host=q['host'],threshold=threshold)
    algo.begin(SimpleNamespace(obs=ref.obs()))
    while not ref.finished:
        obs=ref.obs()
        nontrivial=len(obs['legal'])>1
        if nontrivial and nonforced>=threshold and (p:=candidates(obs)):
            card=tuple(p[3])
            case.update(status='setup',setup_action=card,cash=p[4],setup_card=obs['hand'][card[1]],
                        prefix=prefix,nonforced_before=nonforced,bank=algo.bank,turn=obs['exam']['turn'],prefix_soft=casesoft,
                        obs_hash=hashlib.sha256(json.dumps(obs,sort_keys=True).encode()).hexdigest())
            break
        if nontrivial:
            seed=decision_seed(obs)
            sanitized=ref.sample_world(random.Random(f"prep-rollin/v1/{seed}"))
            context=SimpleNamespace(obs=obs,worlds=lambda n:[sanitized.clone()] if n==1 else [],deadline=time.monotonic()+10.,
                                    budget=10.,record_incumbent=lambda a:None)
            answer=algo.decide(context);action=tuple(answer.action);casesoft+=bool(answer.meta.get('cutoff'))
        else:action=tuple(obs['legal'][0])
        assert action in ref.legal()
        ref.step(action);prefix.append(action);nonforced+=nontrivial
    else:
        case.update(status='no_setup',prefix=prefix,nonforced_before=nonforced,bank=algo.bank,prefix_soft=casesoft)
    write(out,case)
    return key
def main():
    p=argparse.ArgumentParser();p.add_argument('--workers',type=int,default=3);a=p.parse_args()
    d=read(HERE/'panel.json')
    with ProcessPoolExecutor(a.workers,mp_context=mp.get_context('spawn')) as pool:
        for key in pool.map(one,[(q,i,d['window_start_nonforced'][i]) for i in range(4) for q in d['questions']]):print(key,flush=True)
if __name__=='__main__':main()
