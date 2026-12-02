"""Compare terminal scores and time on unscored development screens before freezing."""
from collections import Counter
import json
import sys
import time
from probe import HERE, WS, PublicPolicy, engine, Referee
from conditional import propose, rollout, world_stream, canonical_world, decision_seed
from batch_rollout import many
import random


def main():
    from npc_runtime import install
    engine.setup();install()
    mode_name=sys.argv[2] if len(sys.argv)>2 else 'old'
    policy = PublicPolicy(mode=mode_name,threads=1)
    q=json.loads((WS/'gkbench-six-20261201/bench/panel.json').read_text())['questions'][0]
    cfg=json.loads((WS/'gkbench-p3-full-20261201/questions'/(q['id']+'.json')).read_text())
    ref = Referee(cfg,3010902)
    pos = int(sys.argv[1]) if len(sys.argv)>1 else 0
    if pos>0:
        moves = json.loads((WS/'gkbench-six-20261201/headroom/receipts/primary/wall/A-fan_budget'/q['id']/'0.json').read_text())
        ref = Referee(cfg,moves['seed'])
        for step in moves['moves'][:pos]:ref.step(step['action'])
    obs=ref.obs();w=canonical_world(ref.sample_world(random.Random(41101)),decision_seed(obs))
    plans=propose(w,obs,policy);worlds=list(world_stream(w,obs,'profile-speed',2));outputs={};scores={}
    for mode in (['batch','scalar'] if pos==0 else ['scalar','batch']):
        stats=Counter();cache={};start=time.perf_counter();cpu=time.process_time()
        if mode=='batch':scores[mode]=many(worlds,obs,plans,policy,stats)
        else:scores[mode]=[[rollout(x,obs,p,policy,cache=cache,stats=stats) for x in worlds] for p in plans]
        outputs[mode]=dict(sec=time.perf_counter()-start,cpu=time.process_time()-cpu,stats=stats,scores=scores[mode])
        print(mode,outputs[mode],flush=True)
    assert scores['batch']==scores['scalar']
    tag = '' if mode_name=='old' else mode_name+'-'
    (HERE/f'batch-probe-{tag}{pos}.json').write_text(json.dumps(outputs,indent=2)+'\n')

if __name__=='__main__':main()
