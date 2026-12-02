"""Run exactly two predeclared policies, blind to true deals, with score-free progress logs."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
import time

HERE=Path(__file__).resolve().parent
STUDY=HERE.parent
WORK=STUDY.parent
BENCH=WORK/'gkbench-p4-20261201/bench'
RELEASE=WORK/'gkbench-baselines-release/algorithms'
PANEL=HERE/'panel.json'
PANEL_SHA='486bfc0f080ec4bc89ce5c97db80b157ccc07d1960e83d370a5f406759c583aa'
sys.path.insert(0,str(BENCH))
import runner
sys.path[:0]=[str(STUDY),str(RELEASE)]
ORIGINAL_SCORER, ORIGINAL_WRITE=runner.scorer,runner.write

def read(path):
    return json.loads(path.read_bytes())

@lru_cache
def freeze(arm):
    assert runner.sha(PANEL)==PANEL_SHA
    files=[HERE/'run.py',PANEL,BENCH/'runner.py',BENCH/'baseline.py',
           WORK/'gkbench-p3-full-20261201/npc_runtime.py']
    files.extend(RELEASE/f for f in ('ghl_uinet_prior.py','ghl_p3.py','ghl_public_history_p3.py','ghl_neural_top_two.py','ghl_fan_budget.py','ghl_fan_weights.json'))
    if arm=='challenger':
        # Hand this file from the development team to both hosts BEFORE the first test.
        selected=read(HERE/'nomination.json')
        extra={WORK/key:val for key,val in selected['files'].items()}
        assert STUDY/'challenger.py' in extra
        assert all(runner.sha(path)==val for path,val in extra.items())
        files.extend(extra)
        files.append(HERE/'nomination.json')
    doc={str(path.relative_to(WORK)):runner.sha(path) for path in files}
    target=HERE/f'freeze-{arm}.json'
    if not target.exists():
        ORIGINAL_WRITE(target,doc)
    assert read(target)==doc,(arm,'frozen-file mismatch')
    return target

def scorer(channel, arm, threads):
    class Meter:
        def __init__(self, threads):
            if arm=='fan':
                from ghl_fan_budget import FanBudget as Policy
            elif arm=='challenger':
                from challenger import Challenger as Policy
            else:raise ValueError(arm)
            self.impl=Policy(threads=threads)
        def begin(self,ctx):
            if hasattr(self.impl,'begin'):self.impl.begin(ctx)
        def decide(self,ctx):
            start=time.process_time()
            d=self.impl.decide(ctx)
            d.meta['policy_cpu_seconds']=time.process_time()-start
            return d
    runner.MeteredBaseline=Meter
    ORIGINAL_SCORER(channel,arm,threads)

def save(path,doc):
    ORIGINAL_WRITE(path,dict(**doc,policy_manifest_sha256=runner.sha(freeze(doc['arm'])),model_sha256=runner.sha(Path(os.environ['GKMS_UINET_MODEL']))))

def one(job):
    runner.PLAN,runner.DIGEST=PANEL,PANEL_SHA
    runner.scorer,runner.write=scorer,save
    path,_=runner.play(job)
    return path

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--arms',nargs='+',choices=('fan','challenger'),required=True)
    ap.add_argument('--host',choices=('mac','lan'),required=True)
    ap.add_argument('--workers',type=int,required=True)
    ap.add_argument('--slots',type=int,default=4)
    ap.add_argument('--out',type=Path,default=HERE/'receipts')
    a=ap.parse_args()
    assert 1<=a.slots<=4 and 1<=a.workers<=12
    for arm in a.arms:freeze(arm)
    candidates=[q for q in read(PANEL)['questions'] if q['host']==a.host]
    jobs=[]
    for i in range(a.slots):
        for j,q in enumerate(candidates):
            shift=(i+j)%len(a.arms)
            for arm in a.arms[shift:]+a.arms[:shift]:
                if not(a.out/'wall'/arm/q['id']/f'{i}.json').exists():
                    jobs.append((q,i,arm,'wall',2,a.out))
    print('scheduled',len(jobs),flush=True)
    with ProcessPoolExecutor(max_workers=a.workers,mp_context=mp.get_context('spawn')) as pool:
        for future in as_completed([pool.submit(one,job) for job in jobs]):
            print('complete',future.result(),flush=True)
if __name__=='__main__':
    main()
