"""Run candidate development games separately from the sealed HIF panel."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import multiprocessing as mp
from pathlib import Path
import sys
import time

HERE=Path(__file__).resolve().parent
STUDY=HERE.parent
WORK=STUDY.parent
sys.path.insert(0,str(WORK/'gkbench-p4-20261201/bench'))
import runner
sys.path[:0]=[str(WORK/'gkbench-baselines-release/algorithms'),str(STUDY)]
BASE_SCORER=runner.scorer

def scorer(channel,arm,threads):
    class Meter:
        def __init__(self,threads):
            import importlib
            path=json.loads((HERE/'entries.json').read_bytes())[arm]
            cls=getattr(importlib.import_module(path[0]),path[1])
            self.impl=cls(threads=threads)
        def begin(self,ctx):
            self.impl.begin(ctx)
        def decide(self,ctx):
            start=time.process_time()
            d=self.impl.decide(ctx)
            d.meta['policy_cpu_seconds']=time.process_time()-start
            return d
    runner.MeteredBaseline=Meter
    BASE_SCORER(channel,arm,threads)

def one(job):
    runner.scorer=scorer
    receipt,score=runner.play(job)
    return receipt

def main():
    p=argparse.ArgumentParser()
    p.add_argument("arm")
    p.add_argument("--workers",type=int,default=2)
    a=p.parse_args()
    qs=json.loads((WORK/'gkbench-six-20261201/confirm/panel.json').read_text())['questions']
    out=HERE/'receipts'
    jobs=[(q,i,a.arm,'wall',2,out) for i in range(2) for q in qs if not(out/'wall'/a.arm/q['id']/f'{i}.json').exists()]
    with ProcessPoolExecutor(a.workers,mp_context=mp.get_context('spawn')) as pool:
        for f in pool.map(one,jobs): print(f,flush=True)
if __name__=='__main__':main()
