"""Paired late-game suffixes rejoined to original primary-training FanBudget prefixes."""
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
import argparse
import hashlib
import json
import random
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0,str(ROOT/'gkbench-p3-full-20261201'))
from validated_guarded import Challenger

@lru_cache(maxsize=1)
def policy():
    from gkbench import engine
    engine.setup()
    from npc_runtime import install
    install()
    return Challenger(threads=1)

def game(job):
    from gkbench.referee import Referee
    q,slot = job
    algo = policy()
    qid=q['id']
    benchmark=ROOT/'gkbench-six-20261201/headroom/receipts/primary/wall/A-fan_budget'/qid/f'{slot}.json'
    d=json.loads(benchmark.read_bytes())
    load=json.loads((ROOT/'gkbench-p3-full-20261201/questions'/f'{qid}.json').read_bytes())
    ref=Referee(load,d['seed'])
    index=0
    bank=0
    actions=[]
    rng=random.Random(814)
    ctx=SimpleNamespace(worlds=lambda n:[ref.sample_world(rng) for _ in range(n)], budget=10.)
    algo.begin(ctx)
    while not ref.finished:
        obs=ref.obs()
        if obs['exam']['limit']-obs['exam']['turn'] <= 3:
            break
        rec=d['moves'][index]
        ref.step(tuple(rec['action'])); actions.append(rec['action'])
        bank=rec['metrics'].get('final_credit',bank)
        index+=1
    algo.bank=bank
    suffix=[]
    while not ref.finished:
        start=time.monotonic()
        ctx.obs=ref.obs()
        ctx.deadline=start+10.
        mv=algo.decide(ctx)
        seconds=time.monotonic()-start
        if seconds>10:
            raise RuntimeError('deadline exceeded')
        ref.step(mv.action)
        actions.append(mv.action)
        suffix.append(dict(seconds=round(seconds,4),action=mv.action,**mv.meta))
    verify=Referee(load,d['seed'])
    for a in actions:
        verify.step(tuple(a))
    assert verify.finished and ref.score==verify.score
    result=dict(qid=qid,group=q['specialty'],slot=slot,seed=d['seed'],baseline=d['score'],score=ref.score,
                shared_prefix=index,suffix=suffix,moves=actions)
    out=HERE/'training-guarded'/qid/f'{slot}.json'
    out.parent.mkdir(exist_ok=True,parents=True)
    out.write_text(json.dumps(result))
    return (qid,slot,d['score'],ref.score,sum(bool(x.get('valid_changed')) for x in suffix))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--slots',type=int,default=2)
    parser.add_argument('--workers',type=int,default=2)
    args=parser.parse_args()
    rows=json.loads((ROOT/'gkbench-six-20261201/bench/panel.json').read_bytes())['questions']
    jobs=[(q,s) for s in range(args.slots) for q in rows if not (HERE/'training-guarded'/q['id']/f'{s}.json').exists()]
    with ProcessPoolExecutor(args.workers) as pool:
        for result in pool.map(game,jobs):
            print(*result,flush=True)
