"""Counterbalanced paired CPU and wall timing on twelve separately selected development screens."""
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
import random
import sys
import time
HERE=Path(__file__).resolve().parent
STUDY=HERE.parent
WS=STUDY.parent
sys.path[:0]=[str(STUDY/'planner'),str(STUDY/'learn'),str(WS/'gkbench-p3-full-20261201'),str(WS/'gkbench-six-20261201/fairjudge')]
from conditional import canonical_world,decision_seed,propose,rollout,world_stream
from share_tail import score_world
from public_policy import PublicPolicy
from npc_runtime import install
from gkbench import engine
from fairjudge import rebuild

def read(p):return json.loads(p.read_bytes())
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def main():
    engine.setup();install()
    pi=PublicPolicy('old',threads=1)
    roster=read(WS/'gkbench-six-20261201/bench/panel.json')['questions']
    groups=defaultdict(list)
    for q in roster:groups[q['specialty']].append(q)
    cases=[]
    for k,qs in sorted(groups.items()):
        for i,q in enumerate(sorted(qs,key=lambda r:digest('tail-speed/r1/'+r['id']))[:2]):
            rec=read(WS/'gkbench-six-20261201/headroom/receipts/primary/wall/A-fan_budget'/q['id']/'0.json')
            possible=[i for i,m in enumerate(rec['moves']) if len(m['metrics'].get('root_values',[]))>=2]
            section=possible[:(len(possible)+1)//2] if i==0 else possible[(len(possible)+1)//2:]
            step=min(section,key=lambda j:digest('tail-audit/'+str(j)+q['id']))
            cases.append((q,rec,step))
    rows=[]
    for i,(q,rec,step) in enumerate(cases):
        r=rebuild(rec,step);obs=r.obs();base=canonical_world(r.sample_world(random.Random('tail-speed/canonical/'+q['id'])),decision_seed(obs))
        plans=propose(base,obs,pi);worlds=list(world_stream(base,obs,'selection',2))
        # Both methods use the same complete scorer and the same per-decision public-obs action cache.
        expected=None
        for repeat in range(2):
            order=['scalar','shared'] if (repeat+i)%2==0 else ['shared','scalar']
            for mode in order:
                cache={};stats=Counter()
                t=time.perf_counter();c=time.process_time()
                if mode=='scalar':
                    mat=[[rollout(w,obs,p,pi,cache=cache,stats=stats) for w in worlds] for p in plans]
                else:mat=list(map(list,zip(*(score_world(w,obs,plans,pi,cache,stats) for w in worlds))))
                cpu=time.process_time()-c;wall=time.perf_counter()-t
                if expected is None:expected=mat
                assert mat==expected,(q['id'],step)
                rows.append(dict(id=q['id'],specialty=q['specialty'],index=step,repeat=repeat,mode=mode,wall=wall,cpu=cpu,matrix=mat,stats=dict(stats)))
        print(q['id'],step,flush=True)
    (HERE/'timings.json').write_text(json.dumps(rows,indent=2)+'\n')
if __name__=='__main__':main()
