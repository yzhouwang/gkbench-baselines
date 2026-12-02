"""A rules-67 time-limited five-arm test; the search process never receives the true game."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
WORK = STUDY.parent
BENCH = WORK/'gkbench-p4-20261201/bench'
RELEASE = WORK/'gkbench-baselines-release/algorithms'
PANEL = HERE/'panel.json'
PANEL_SHA = '7a4a7c31d341e51d5ffe00ccf491c3894abc3d00c90d4e4cd385ca181c21ca17'
sys.path.insert(0, str(BENCH))
import runner
sys.path[:0] = [str(RELEASE), str(STUDY/'planner'), str(STUDY/'learn')]
ORIGINAL_SCORER, ORIGINAL_WRITE = runner.scorer, runner.write
ARMS = ('fan','old','new','old_plan','new_plan')

def read(path):
    return json.loads(path.read_bytes())

def source_files(arm):
    common = [HERE/'run.py', PANEL, BENCH/'runner.py', BENCH/'baseline.py',
              WORK/'gkbench-p3-full-20261201/npc_runtime.py', RELEASE/'ghl_uinet_prior.py']
    if arm == 'fan' or arm.endswith('_plan'):
        common += [RELEASE/n for n in ('ghl_p3.py','ghl_public_history_p3.py','ghl_neural_top_two.py','ghl_fan_budget.py','ghl_fan_weights.json')]
    if arm in ('new','old_plan','new_plan'):
        common.append(STUDY/'learn/public_policy.py')
    if arm.startswith('new'):
        common.append(STUDY/'learn/weights.json')
    if arm.endswith('_plan'):
        common.append(STUDY/'planner/conditional.py')
    return common

def freeze(arm):
    if runner.sha(PANEL) != PANEL_SHA:
        raise ValueError('Panel drift')
    target = HERE/f'freeze-{arm}.json'
    doc = {str(p.relative_to(WORK)):runner.sha(p) for p in source_files(arm)}
    if not target.exists():
        ORIGINAL_WRITE(target, doc)
    if read(target) != doc:
        raise ValueError(f'Frozen code changed for {arm}.')
    return target

def score(channel, arm, threads):
    from gkbench.algos.base import Decision
    from ghl_fan_budget import FanBudget
    from ghl_uinet_prior import PublicPolicy as ReleasedUINet
    class Meter:
        def __init__(self, threads):
            if arm == 'fan':
                self.impl = FanBudget(threads=threads)
            elif arm == 'old':
                self.impl = ReleasedUINet(threads=1)
            else:
                from public_policy import PublicPolicy
                self.impl = PublicPolicy(mode='new' if arm.startswith('new') else 'old',threads=1)
                if arm.endswith('_plan'):
                    from conditional import ConditionalPlanner
                    self.impl = ConditionalPlanner(self.impl)
        def begin(self,ctx):
            if hasattr(self.impl,'begin'):
                self.impl.begin(ctx)
        def decide(self,ctx):
            tick = time.process_time()
            if arm == 'old':
                p = self.impl.probabilities(ctx.obs)
                i = max(range(len(p)), key=p.__getitem__)
                decision = Decision(tuple(ctx.obs['legal'][i]), {})
            elif arm == 'new':
                decision = Decision(tuple(self.impl.act(ctx.obs)), {})
            else:
                decision = self.impl.decide(ctx)
            decision.meta['policy_cpu_seconds'] = time.process_time()-tick
            decision.meta['legal_count'] = len(ctx.obs['legal'])
            return decision
    runner.MeteredBaseline = Meter
    ORIGINAL_SCORER(channel,arm,threads)

def save(path, doc):
    manifest=freeze(doc['arm'])
    ORIGINAL_WRITE(path,dict(**doc,policy_manifest_sha256=runner.sha(manifest),
                            model_sha256=runner.sha(Path(os.environ['GKMS_UINET_MODEL']))))

def one(job):
    runner.PLAN,runner.DIGEST = PANEL,PANEL_SHA
    runner.scorer,runner.write = score,save
    return runner.play(job)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--arms',nargs='+',choices=ARMS,required=True)
    ap.add_argument('--shard',choices=['even','odd','all'],required=True)
    ap.add_argument('--workers',type=int,choices=(1,2,3),default=3)
    ap.add_argument('--slots',type=int,choices=(2,4),default=4)
    opts=ap.parse_args()
    for arm in opts.arms:
        freeze(arm)
    qs=read(PANEL)['questions']
    out=HERE/'receipts'
    jobs=[]
    for slot in range(opts.slots):
        for i,q in enumerate(qs):
            if opts.shard!='all' and i%2!=int(opts.shard=='odd'):
                continue
            rotated=opts.arms[(slot+i)%len(opts.arms):]+opts.arms[:(slot+i)%len(opts.arms)]
            jobs.extend((q,slot,a,'wall',2,out) for a in rotated
                        if not(out/'wall'/a/q['id']/f'{slot}.json').exists())
    print('games',len(jobs),flush=True)
    with ProcessPoolExecutor(max_workers=opts.workers,mp_context=mp.get_context('spawn')) as pool:
        for done in as_completed([pool.submit(one,j) for j in jobs]):
            path,score=done.result()
            print('complete',path,flush=True)

if __name__=='__main__':
    main()
