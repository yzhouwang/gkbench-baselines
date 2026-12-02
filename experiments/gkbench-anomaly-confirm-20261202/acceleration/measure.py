"""Single-thread, paired measurements on the 8 Anomaly families of the training panel."""
from collections import Counter
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import random
import sys
import time
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]
sys.path.insert(0,str(WORK/'gkbench-fan-challenge-20261202'))
sys.path.insert(0,str(WORK/'gkbench-p3-full-20261201'))
from proposer import challenger as frozen
from gkbench import engine
from gkbench.referee import Referee
from gkbench.worlds import export_world,import_world
from npc_runtime import install
from votes import paired_nominee

def read(path):
    return json.loads(path.read_bytes())

def reference(routes,outside,predicted,menu):
    votes=Counter(tuple(x.path[0]) for x in routes if x.path)
    best=max(predicted[a] for a in menu)
    eligible=[a for a in outside if votes[a]>=2 and (votes[a]>=4 or predicted[a]>=best-.15)]
    return max(eligible, key=lambda a:(votes[a],predicted[a]),default=None)

def inputs(q,slot,policy):
    target=q['id']
    previous=read(WORK/'gkbench-six-20261201/headroom/receipts/primary/wall/A-fan_budget'/target/f'{slot}.json')
    ref=Referee(read(WORK/'gkbench-p3-full-20261201/questions'/f'{target}.json'),previous['seed'])
    possible=[i for i,x in enumerate(previous['moves']) if x['metrics'].get('allocation')=='ordinary']
    if not possible:return []
    candidates=sorted(set([possible[0],possible[len(possible)//2],possible[-1]]))
    contexts=[]
    for i,m in enumerate(previous['moves']):
        if i in candidates:
            obs=ref.obs()
            policy.propose(obs,list(map(tuple,obs['legal'])))
            outside=[a for a in policy.predicted if a not in policy.menu and a[0]!='end']
            if outside:
                world=ref.sample_world(random.Random(f"accel-train/{target}/{slot}/{i}"))
                blob=export_world(world)
                contexts.append(dict(q=target,slot=slot,move=i,bank=m['metrics']['initial_credit'],
                                     obs=obs,blob=blob,menu=policy.menu,pred=dict(policy.predicted),outside=outside))
        ref.step(tuple(m['action']))
        if i>=candidates[-1]:break
    return contexts

def stage(policy,screen,fast):
    seed=frozen.decision_seed(screen['obs'])^0x177766AC
    canonical=frozen.canonical_world(import_world(screen['blob']),seed)
    routes=frozen.make_worlds(canonical,seed,'iid',count=6)
    search=frozen.WorldSearch(policy.threads,6,None)
    if fast:
        action,used=paired_nominee(routes,search,screen['outside'],screen['pred'],screen['menu'])
    else:
        search.complete(routes)
        action=reference(routes,screen['outside'],screen['pred'],screen['menu'])
        used=6
    return action,used,search.stats['native_searches']

@contextmanager
def vote_patch(policy):
    # Experiment process only: the ranker and evaluation code stay identically frozen.
    original=frozen.WorldSearch
    class ShortScreen(original):
        def complete(self,lines):
            outside=[a for a in policy.predicted if a not in policy.menu and a[0]!='end']
            upstream=SimpleNamespace(complete=super().complete)
            paired_nominee(lines,upstream,outside,policy.predicted,policy.menu)
    frozen.WorldSearch=ShortScreen
    try:yield
    finally:frozen.WorldSearch=original

def complete(policy,screen,fast):
    ctx=SimpleNamespace(obs=screen['obs'],worlds=lambda n:[import_world(screen['blob'])],
                        deadline=None,budget=0,record_incumbent=None)
    policy.begin(ctx)
    policy.bank=screen['bank']
    if fast:
        with vote_patch(policy): answer=policy.decide(ctx)
    else: answer=policy.decide(ctx)
    return answer.action,answer.meta['root_values'],answer.meta['native_searches']

def compare(policy,context,fn,repeat):
    rows=[]
    result={}
    for index in range(repeat):
        order=(True,False) if (context['move']+index)%2 else (False,True)
        for fast in order:
            started=time.perf_counter(); cpu=time.process_time()
            values=fn(policy,context,fast)
            elapsed=time.perf_counter()-started
            rows.append(dict(fast=fast,repeat=index,wall=elapsed,cpu=time.process_time()-cpu,
                             native=values[2]))
            if fn is stage:
                rows[-1]['used']=values[1]
                deterministic=values[0]
            else:
                deterministic=values[:2]
            if result and deterministic!=result['answer']:
                raise ValueError(('action or evaluated-root mismatch',context['q'],context['move'],fn.__name__))
            result['answer']=deterministic
            # Respect the official match's CPU allocation. Sleeping takes place outside the timers.
            time.sleep(min(elapsed,.35))
    return dict(question=context['q'],move=context['move'],answer=result['answer'],runs=rows)

def main():
    engine.setup()
    install()
    study=WORK/'gkbench-six-20261201/bench/panel.json'
    qs=[q for q in read(study)['questions'] if q['specialty'] in ('FULL_POWER','CONCENTRATION')]
    policy=frozen.Challenger(threads=1)
    counted=[]; timed=[]
    # Every eligible first/middle/last ordinary move is retained for counts and ballot time.
    # The middle retained screen per family also receives the complete-decision measurement.
    for q in qs:
        contexts=inputs(q,0,policy)
        for ctx in contexts:
            counted.append(compare(policy,ctx,stage,2))
        if contexts:
            timed.append(compare(policy,contexts[len(contexts)//2],complete,2))
        print(q['id'],len(contexts),'done',flush=True)
    (HERE/'training.json').write_text(json.dumps(dict(panel_sha=hashlib.sha256(study.read_bytes()).hexdigest(),
                    families=len(qs),threads=1,counted=counted,full=timed),indent=2)+'\n')
    print('OK',len(counted),len(timed))

if __name__=='__main__':main()
