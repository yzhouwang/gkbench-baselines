"""Alternating wall and process CPU timing at one final-quarter state per training specialty."""
from collections import defaultdict
import argparse
import importlib
import json
from pathlib import Path
import random
import sys
import time
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path[:0]=[str(HERE),str(ROOT/'gkbench-p3-full-20261201'),str(ROOT/'gkbench-baselines-release/algorithms')]
from gkbench import engine
from gkbench.referee import Referee
from ghl_fan_budget import FanBudget
from npc_runtime import install

def go(module):
    engine.setup()
    install()
    fan=FanBudget(threads=1)
    alt=importlib.import_module(module).Challenger(threads=1)
    qs=json.loads((ROOT/'gkbench-six-20261201/bench/panel.json').read_bytes())['questions']
    rows=[]
    seen=set()
    turns=2 if module=='challenger' else 4
    for q in qs:
        if q['specialty'] in seen:continue
        seen.add(q['specialty'])
        qid=q['id']
        spec=json.loads((ROOT/'gkbench-p3-full-20261201/questions'/f'{qid}.json').read_bytes())
        historic=json.loads((ROOT/'gkbench-six-20261201/headroom/receipts/primary/wall/A-fan_budget'/qid/'0.json').read_bytes())
        i=0
        bank=0
        ref=Referee(spec,q['seeds'][0])
        while not ref.finished:
            obs=ref.obs()
            if obs['exam']['limit']-obs['exam']['turn']<turns and len(obs['legal'])>=2:
                break
            s=historic['moves'][i]
            bank=s['metrics'].get('final_credit',bank)
            ref.step(tuple(s['action']));i+=1
        if ref.finished:continue
        for repeat in [0,1]:
            ordered=[('fan',fan),('alt',alt)]
            if (len(seen)+repeat)%2:ordered.reverse()
            for name,policy in ordered:
                rng=random.Random(19491)
                ctx=SimpleNamespace(obs=obs, worlds=lambda n:[ref.sample_world(rng) for _ in range(n)],
                                    budget=10.,deadline=time.monotonic()+10.)
                policy.begin(ctx);policy.bank=bank
                t=time.monotonic(); c=time.process_time()
                decision=policy.decide(ctx)
                rows.append(dict(qid=qid,decision=i,arm=name,repeat=repeat,action=decision.action,
                                 seconds=time.monotonic()-t,cpu=time.process_time()-c))
    p=HERE/f'timing-{module}.json'
    p.write_text(json.dumps(rows,indent=2)+'\n')
    print(module,len(rows),dict((arm,round(sum(x['seconds'] for x in rows if x['arm']==arm),3)) for arm in ['fan','alt']))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('module');go(ap.parse_args().module)
