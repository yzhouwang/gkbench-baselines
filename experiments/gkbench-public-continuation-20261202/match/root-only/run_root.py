"""Full independent games with the unchanged published-study planner and greedy real suffix."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import run
from conditional import ConditionalPlanner, FOLLOWUPS
from gkbench.algos.base import Decision
from public_policy import PublicPolicy

class RootOnly(ConditionalPlanner):
    def __init__(self,threads):
        super().__init__(PublicPolicy(mode='old',threads=1))
    def decide(self,ctx):
        tick=time.process_time()
        if self.remaining is None:
            choice=super().decide(ctx)
        else:
            # The cursor is the original planner's scheduler. Its rules only affect future
            # real actions: frozen validation still executes every rule exactly as before.
            self.remaining.depth+=1
            if self.remaining.depth==FOLLOWUPS:
                self.remaining=None
            choice=Decision(tuple(self.policy.act(ctx.obs)),{'committed_followups':1})
        choice.meta['policy_cpu_seconds']=time.process_time()-tick
        choice.meta['legal_count']=len(ctx.obs['legal'])
        return choice

def score(channel,arm,threads):
    run.runner.MeteredBaseline=RootOnly
    run.ORIGINAL_SCORER(channel,arm,threads)

def freeze():
    original=run.freeze('old_plan')
    meta={'old_plan_manifest':run.runner.sha(original),'new_code':run.runner.sha(HERE/'run_root.py'),
          'protocol':run.runner.sha(HERE/'PROTOCOL.md'),'panel':run.PANEL_SHA}
    p=HERE/'freeze.json'
    if p.exists():
        assert json.loads(p.read_bytes())==meta
    else:
        run.ORIGINAL_WRITE(p,meta)
    return p

def save(path,doc):
    run.ORIGINAL_WRITE(path,dict(**doc,policy_manifest_sha256=run.runner.sha(freeze()),
                                 model_sha256=run.runner.sha(Path(os.environ['GKMS_UINET_MODEL']))))

def one(job):
    run.runner.PLAN,run.runner.DIGEST=run.PANEL,run.PANEL_SHA
    run.runner.scorer,run.runner.write=score,save
    return run.runner.play(job)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--shard',choices=('even','odd'),required=True)
    ap.add_argument('--workers',type=int,choices=(1,2,3),default=3)
    args=ap.parse_args()
    freeze()
    out=HERE/'receipts'
    jobs=[(q,slot,'root_only','wall',2,out) for slot in range(4)
          for i,q in enumerate(run.read(run.PANEL)['questions']) if i%2==int(args.shard=='odd')
          and not (out/'wall/root_only'/q['id']/f'{slot}.json').exists()]
    with ProcessPoolExecutor(max_workers=args.workers,mp_context=mp.get_context('spawn')) as pool:
        for fut in as_completed([pool.submit(one,j) for j in jobs]):
            path,_=fut.result()
            print('complete',path,flush=True)

if __name__=='__main__':
    main()
