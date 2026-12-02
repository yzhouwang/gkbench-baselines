"""Independent full games on untouched natural decks through the isolated GKBench runner."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
import time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
for folder in ('gkbench-p4-20261201/bench','gkbench-p4-20261201/reveal',
               'gkbench-public-continuation-20261202/planner/setup',
               'gkbench-baselines-release/algorithms',HERE.parent.name):
    sys.path.insert(0,str(ROOT/folder))
import runner
ORIGINAL_SCORER=runner.scorer
PANEL=HERE/'panel.json'
PANEL_SHA='51312ab87ef2921486a7b07a3c491765c07748791fb57d5e674fc81a84dbc04c'
ARMS=('F','B','C')

class OneIntervention:
    def __init__(self,arm,threads):
        from ghl_fan_budget import FanBudget
        from controllers import create_policy
        self.fan=FanBudget(threads=threads)
        self.net=create_policy(threads) if arm!='F' else None
        self.arm=arm

    def begin(self,ctx):
        self.fan.begin(ctx)
        self.armed=self.complete=False
        self.cursor=None

    def decide(self,ctx):
        from controllers import build_hint,consume_hint,replan
        from gkbench.algos.base import Decision
        from setup_cases import candidates
        t=time.process_time()
        obs=ctx.obs;legal=list(map(tuple,obs['legal']))
        extra={}
        if self.armed:
            hint=None
            if self.cursor is not None:
                hint,meta=consume_hint(self.cursor,obs)
                extra['consume']=meta
            if len(legal)>1:
                # Independent online calls; never borrow another arm's proposals or scores.
                best=tuple(self.net.act(obs))
                ctx.record_incumbent(best)
                action,plan=replan(obs,ctx.worlds(1)[0],hint,self.arm,self.net,4,
                                   max(0.001,ctx.deadline-time.monotonic()))
                self.complete=True;self.armed=False
                meta=dict(intervention=True,hint=hint,replan=plan,initial_credit=self.fan.bank,
                          final_credit=self.fan.bank,cutoff=plan.get('cutoff',0))
                meta.update(extra,policy_cpu_seconds=time.process_time()-t,legal_count=len(legal))
                return Decision(action,meta)

        decision=self.fan.decide(ctx)
        action=tuple(decision.action)
        if self.arm!='F' and not (self.armed or self.complete) and len(legal)>1:
            pair=candidates(obs)
            if pair and action==tuple(pair[3]):
                self.armed=True
                extra['natural_setup']=True
                extra['setup_card']=obs['hand'][action[1]]
                if self.arm=='B':
                    self.cursor,prep=build_hint(obs,ctx.worlds(1)[0],action,policy=self.net,deadline=ctx.deadline)
                    extra['prep']=prep
        decision.meta.update(extra,policy_cpu_seconds=time.process_time()-t,legal_count=len(legal))
        return decision


def scorer(channel,arm,threads):
    runner.MeteredBaseline=lambda threads:OneIntervention(arm,threads)
    ORIGINAL_SCORER(channel,arm,threads)


def read(p):return json.loads(p.read_bytes())


def freeze():
    files=[HERE/n for n in ('design.md','panel.json','select_panel.py','play.py','verify_games.py','summarize.py')]
    frozen=read(HERE.parent/'freeze.json')
    # Verify and include all existing algorithm and original runner dependencies in the parent manifest.
    files.extend(ROOT/name for name in frozen if not name.startswith(HERE.parent.name+'/'))
    files.extend((HERE.parent/'controllers.py',HERE.parent/'env.sh'))
    for name in frozen:
        if (not name.startswith(HERE.parent.name+'/') or name.endswith('/controllers.py')) and runner.sha(ROOT/name)!=frozen[name]:
            raise RuntimeError('Upstream source changed '+name)
    manifest={str(f.relative_to(ROOT)):runner.sha(f) for f in files}
    manifest['model_onnx']=runner.sha(Path(os.environ['GKMS_UINET_MODEL']))
    manifest['runtime_kernel']=runner.sha(Path(os.environ['GKMSCLIGPU_LIB']))
    target=HERE/'freeze.json'
    if not target.exists():runner.write(target,manifest)
    if read(target)!=manifest or runner.sha(PANEL)!=PANEL_SHA:raise ValueError('Frozen full-game study drift')


def play(job):
    runner.PLAN=PANEL;runner.DIGEST=PANEL_SHA;runner.scorer=scorer
    return runner.play(job)


def main():
    p=argparse.ArgumentParser();p.add_argument('--workers',type=int,choices=(1,2),default=2);a=p.parse_args()
    freeze()
    jobs=[];out=HERE/'receipts'
    for slot in range(2):
        for i,q in enumerate(read(PANEL)['questions']):
            n=(i+slot)%3
            for arm in ARMS[n:]+ARMS[:n]:
                if not(out/'wall'/arm/q['id']/f'{slot}.json').exists():
                    jobs.append((q,slot,arm,'wall',2,out))
    with ProcessPoolExecutor(a.workers, mp_context=mp.get_context('spawn')) as pool:
        for f in as_completed([pool.submit(play,j) for j in jobs]):
            path,_=f.result()
            print(Path(path).relative_to(HERE),flush=True)
if __name__=='__main__': main()
