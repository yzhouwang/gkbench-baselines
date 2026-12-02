"""Frozen natural-start rules-67 exams, isolated public policy worker and independent stock replay."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
import json
import multiprocessing as mp
import os
from pathlib import Path
import resource
import sys
import time
import traceback

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
for src in ('gkbench-p4-20261201/bench','gkbench-baselines-release/algorithms',HERE.parent.name):
    sys.path.insert(0,str(ROOT/src))
import runner

STUDY=HERE/'panel.json'
PANEL_SHA="f917db02a3a92112d8230b524c0f836648ed0b17796929404fa0d0eef41dfdbc"
ORIGINAL_SCORER=runner.scorer


class Metered:
    def __init__(self,arm,threads):
        if arm=='fan':
            from ghl_fan_budget import FanBudget
            self.policy=FanBudget(threads=threads)
        else:
            from penalty_policy import PenaltyOn,PenaltyOff
            self.policy=(PenaltyOn if arm=='on' else PenaltyOff)(threads=threads)

    def begin(self,ctx):
        self.policy.begin(ctx)

    def decide(self,ctx):
        start=time.process_time()
        answer=self.policy.decide(ctx)
        answer.meta.update(policy_cpu_seconds=time.process_time()-start,legal_count=len(ctx.obs['legal']))
        return answer


def scorer(channel,arm,threads):
    runner.MeteredBaseline=lambda threads:Metered(arm,threads)
    ORIGINAL_SCORER(channel,arm,threads)


def read(path):
    return json.loads(path.read_bytes())


def children_seconds():
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime+usage.ru_stime


def freeze(arms):
    assert runner.sha(STUDY)==PANEL_SHA
    fixed=[HERE/n for n in ['design.md','panel.json','select_panel.py','play.py','env.sh']]
    fixed += [runner.HERE/n for n in ('runner.py','baseline.py')]
    fixed += [ROOT/'gkbench-baselines-release/algorithms'/n for n in
              ('ghl_fan_budget.py','ghl_fan_weights.json','ghl_neural_top_two.py','ghl_public_history_p3.py','ghl_p3.py','ghl_uinet_prior.py')]
    refs={str(p.relative_to(ROOT)):runner.sha(p) for p in fixed}
    refs.update(onnx_sha=runner.sha(Path(os.environ['GKMS_UINET_MODEL'])),
                benchmark_kernel_sha=runner.sha(Path(os.environ['GKMSCLIGPU_LIB'])))
    if arms!=['fan']:
        # Parent's operator and native components must already be sealed on this host.
        seal=HERE.parent/'operator-freeze.json'
        if not seal.exists():raise RuntimeError('Missing operator-freeze.json')
        for file,digest in read(seal).items():
            if runner.sha(HERE.parent/file)!=digest:raise ValueError('Frozen operator drift '+file)
        refs['operator_freeze_sha']=runner.sha(seal)
    out=HERE/('baseline-freeze.json' if arms==['fan'] else 'challenger-freeze.json')
    if out.exists() and read(out)!=refs:raise ValueError('Frozen benchmark inputs drifted')
    runner.write(out,refs)
    return runner.sha(out)


def play(job):
    args,manifest_sha=job
    q,slot,arm,_,_,_=args
    runner.PLAN=STUDY;runner.DIGEST=PANEL_SHA;runner.scorer=scorer
    start=time.monotonic();cpu=children_seconds()
    try:
        target,_=runner.play(args)
    except Exception:
        error_path=HERE/'errors'/arm/q['id']/f'{slot}.json'
        runner.write(error_path,dict(id=q['id'],slot=slot,arm=arm,traceback=traceback.format_exc(),seconds=time.monotonic()-start,manifest_sha=manifest_sha))
        return arm,q['id'],slot,'error'
    target=Path(target)
    d=read(target)
    d.update(manifest_sha=manifest_sha,child_process_cpu=children_seconds()-cpu,
             total_game_wall=time.monotonic()-start)
    runner.write(target,d)
    return arm,q['id'],slot,'done'


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--phase',choices=['fan','experiment'],required=True)
    p.add_argument('--workers',type=int,default=2)
    args=p.parse_args()
    arms=['fan'] if args.phase=='fan' else ['off','on']
    manifest=freeze(arms);jobs=[];dest=HERE/'receipts'
    for slot in range(2):
        for i,q in enumerate(read(STUDY)['questions']):
            order=arms if (i+slot)%2==0 else list(reversed(arms))
            for a in order:
                if not (dest/'wall'/a/q['id']/f'{slot}.json').exists() and not (HERE/'errors'/a/q['id']/f'{slot}.json').exists():
                    jobs.append(((q,slot,a,'wall',2,dest),manifest))
    with ProcessPoolExecutor(args.workers,mp_context=mp.get_context('spawn')) as pool:
        for f in as_completed([pool.submit(play,j) for j in jobs]):
            print(*f.result(),flush=True)


if __name__=='__main__':main()
