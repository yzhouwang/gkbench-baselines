"""Standalone, public-observation-only 10s matches against the pinned published FanBudget."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor,as_completed
import importlib.util
import json
import multiprocessing as mp
import os
from pathlib import Path
import subprocess
import sys
from threading import Lock
import time

HERE=Path(__file__).resolve().parent
STUDY=HERE.parent
WS=STUDY.parent
RELEASE=WS/'gkbench-baselines-release'
PS=RELEASE/'algorithms'
BENCH=WS/'gkbench-p4-20261201/bench'
sys.path.insert(0,str(BENCH))
import runner
ORIGINAL_SCORE=runner.scorer
ORIGINAL_WRITE=runner.write
PANEL=HERE/'panel.json'
PANEL_SHA='842eb60479bcdb7f3615b78e59f166772237af40b67bc857f50d4347d1db2a35'
COMMIT='36c111ff452be8307806d17440698fe3d2ae5645'
sdk=Path('/private/tmp/gkbench-p3-sdk-20261201')
gkms=Path('/private/tmp/gkbench-p3-rules67')
def read(p):return json.loads(p.read_bytes())

def sources(arm):
    if runner.sha(PANEL)!=PANEL_SHA:raise ValueError('Panel digest mismatch')
    files=[HERE/'run.py',HERE/'local.sh',HERE/'prepare.py',PANEL,BENCH/'runner.py',BENCH/'baseline.py',
           WS/'gkbench-p3-full-20261201/npc_runtime.py',
           WS/'third_party/gkmsuinet/repo/model/gkms_uinet.onnx',
           WS/'gkbench-p3-research-20261201/exact/libgkmscore-memo.dylib']
    source=['ghl_p3.py','ghl_public_history_p3.py','ghl_neural_top_two.py','ghl_fan_budget.py','ghl_fan_weights.json','ghl_uinet_prior.py']
    for n in source:
        # Match immutable Git objects even if HEAD or the worktree moves.
        blob=subprocess.check_output(['git','-C',RELEASE,'show',COMMIT+':algorithms/'+n])
        if (PS/n).read_bytes()!=blob:raise ValueError(n)
        files.append(PS/n)
    if arm=='first':files.append(STUDY/'policy.py')
    return dict(files={str(p.relative_to(WS)):runner.sha(p) for p in files},
                release=COMMIT, sdk=subprocess.check_output(['git','-C',sdk,'rev-parse','HEAD'],text=True).strip(),
                engine=subprocess.check_output(['git','-C',gkms,'rev-parse','HEAD'],text=True).strip(),arm=arm)

def freeze(arm):
    f=HERE/f'freeze-{arm}.json';meta=sources(arm)
    if f.exists() and read(f)!=meta:raise ValueError('Frozen sources differ '+arm)
    if not f.exists():ORIGINAL_WRITE(f,meta)
    return f

def score(channel,arm,threads):
    sys.path.insert(0,str(PS))
    from ghl_fan_budget import FanBudget
    if arm=='base':cls=FanBudget
    else:
        spec=importlib.util.spec_from_file_location('first_conflict_study_policy', STUDY/'policy.py')
        module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module
        spec.loader.exec_module(module);cls=module.FirstConflictFan
    class Meter:
        def __init__(self,threads):
            from GakumasCLI.native.native_search import NativeSearch
            self.impl=cls(threads=threads)
            orig=NativeSearch.policy_search
            self.counts=Counter();lock=Lock()
            def measured(search,*args,**kw):
                path,stats=orig(search,*args,**kw)
                with lock:
                    self.counts.update(measured_native_calls=1,native_expansions=stats['expansions'],native_rollouts=stats['rollouts'],
                                       native_elapsed_seconds=stats['elapsed_seconds'],native_prep_seconds=stats['prep_seconds'])
                return path,stats
            NativeSearch.policy_search=measured
        def begin(self,ctx):self.impl.begin(ctx)
        def decide(self,ctx):
            self.counts.clear()
            t=time.process_time();d=self.impl.decide(ctx)
            d.meta.update(self.counts);d.meta.update(policy_cpu_seconds=time.process_time()-t,legal_count=len(ctx.obs['legal']))
            return d
    runner.MeteredBaseline=Meter
    ORIGINAL_SCORE(channel,arm,threads)

def save(path,doc):
    manifest=freeze(doc['arm'])
    ORIGINAL_WRITE(path,dict(doc,policy_manifest_sha256=runner.sha(manifest)))

def one(job):
    runner.PLAN,runner.DIGEST=PANEL,PANEL_SHA
    runner.scorer,runner.write=score,save
    return runner.play(job)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--arms',nargs='+',choices=['base','first'],required=True)
    ap.add_argument('--workers',type=int,default=3)
    ap.add_argument('--max-jobs',type=int,default=0)
    p=ap.parse_args()
    if p.workers>3:raise ValueError('Study concurrency limit')
    for a in p.arms:freeze(a)
    out=HERE/'receipts';qs=read(PANEL)['questions']
    jobs=[(q,slot,a,'wall',2,out) for slot in (0,1) for ix,q in enumerate(qs)
          for a in (p.arms if (ix+slot)%2==0 else list(reversed(p.arms)))
          if not (out/'wall'/a/q['id']/f'{slot}.json').exists()]
    if p.max_jobs:jobs=jobs[:p.max_jobs]
    print('jobs',len(jobs),flush=True)
    if not jobs:return
    with ProcessPoolExecutor(max_workers=p.workers,mp_context=mp.get_context('spawn')) as pool:
        fut={pool.submit(one,j):j for j in jobs}
        for f in as_completed(fut):
            path,value=f.result();print('finished',path,value,flush=True)
if __name__=='__main__':main()
