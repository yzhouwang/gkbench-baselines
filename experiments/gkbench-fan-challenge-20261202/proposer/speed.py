"""Same-host alternating A/B on predeclared primary public screens. Ratios concern runtime only."""
import hashlib
import json
import random
import statistics
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from challenger import Challenger, FanBudget, HERE, WORK

def main():
    from gkbench import engine
    engine.setup()
    sys.path.insert(0,str(WORK/'gkbench-p3-full-20261201'))
    from npc_runtime import install
    install()
    from gkbench.referee import Referee
    from gkbench.worlds import export_world,import_world
    p=WORK/'gkbench-six-20261201'
    qs=json.loads((p/'bench/panel.json').read_bytes())['questions']
    policies={'fan':FanBudget(threads=2),'proposal':Challenger(threads=2)}
    rows=[]
    for n,q in enumerate(qs):
        src=json.loads((p/'headroom/receipts/primary/wall/A-fan_budget'/q['id']/'0.json').read_bytes())
        cfg=json.loads((WORK/'gkbench-p3-full-20261201/questions'/f'{q["id"]}.json').read_bytes())
        ref=Referee(cfg,src['seed'])
        nonforced=[i for i,m in enumerate(src['moves']) if m['metrics'].get('allocation')=='ordinary']
        if not nonforced:continue
        target=nonforced[n%len(nonforced)]
        for m in src['moves'][:target]: ref.step(tuple(m['action']))
        obs=ref.obs()
        w=export_world(ref.sample_world(random.Random(f'p4:scrub:{q["id"]}:{src["seed"]}:{target}')))
        ctx=SimpleNamespace(obs=obs,worlds=lambda n:[import_world(w)],deadline=None,budget=0,record_incumbent=None)
        result={'question':q['id'],'decision':target}
        for mode in (['fan','proposal'] if n%2==0 else ['proposal','fan']):
            policy=policies[mode];policy.bank=src['moves'][target]['metrics']['initial_credit']
            begin=time.monotonic(); cpu=time.process_time()
            d=policy.decide(ctx)
            result[mode]={'wall':time.monotonic()-begin,'cpu':time.process_time()-cpu,'native':d.meta['native_searches']}
            if mode=='fan' and tuple(d.action)!=tuple(src['moves'][target]['action']):
                raise ValueError((q['id'],'frozen baseline mismatch'))
        rows.append(result)
    (HERE/'speed.json').write_text(json.dumps(rows,indent=2))
    print('timing benchmark',len(rows),{k:sum(r['proposal'][k] for r in rows)/sum(r['fan'][k] for r in rows) for k in ['wall','cpu','native']})
if __name__=='__main__':main()
