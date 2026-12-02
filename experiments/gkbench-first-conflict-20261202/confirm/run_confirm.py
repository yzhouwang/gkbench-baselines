"""Run any disjoint machine shard of the frozen three-way confirmation on the existing referee."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import importlib.util
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
WS = STUDY.parent
BENCH = WS/'gkbench-p4-20261201/bench'
sys.path.insert(0,str(BENCH))
import runner
import budget

PANEL = HERE/'panel.json'
PANEL_HASH = 'f57ad86a71d04cca8ceb4c43d2c1a7727999642e2d5f13f655422adc0d0e6cec'
SOURCE = HERE/'source.json'
ARMS = ('base','first','base12')
original_score = runner.scorer
original_write = runner.write
out = HERE/'receipts'


def seal():
    names = [PANEL, HERE/'run_confirm.py', HERE/'budget.py', STUDY/'policy.py', BENCH/'runner.py',
             BENCH/'baseline.py', WS/'gkbench-p3-full-20261201/npc_runtime.py']
    pub = WS/'gkbench-baselines-release/algorithms'
    for name in ['ghl_p3.py','ghl_public_history_p3.py','ghl_neural_top_two.py','ghl_fan_budget.py','ghl_fan_weights.json','ghl_uinet_prior.py']:
        names.append(pub/name)
    actual = {str(n.relative_to(WS)):runner.sha(n) for n in names}
    if runner.sha(PANEL) != PANEL_HASH:
        raise ValueError('Panel changed since preregistration')
    if SOURCE.exists():
        if json.loads(SOURCE.read_bytes()) != actual:
            raise ValueError('Frozen implementation drift')
    else:
        if not os.environ.get('CREATE_CONFIRM_FREEZE'):
            raise ValueError('Freeze manifest is required.')
        original_write(SOURCE, actual)


def score(channel, arm, threads):
    spec = importlib.util.spec_from_file_location('first_conflict_frozen_study',STUDY/'policy.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    counter, target = budget.attach(module, arm)
    cls = module.FirstConflictFan if arm == 'first' else module.BaseFan

    class Meter:
        def __init__(self, threads):
            self.impl = cls(threads=threads)

        def begin(self, ctx):
            self.impl.begin(ctx)

        def decide(self, ctx):
            counter.clear()
            tick = time.process_time()
            decision = self.impl.decide(ctx)
            decision.meta.update(counter)
            decision.meta['native_transition_cap'] = target
            decision.meta['policy_cpu_seconds'] = time.process_time()-tick
            decision.meta['legal_count'] = len(ctx.obs['legal'])
            if not decision.meta.get('cutoff') and counter['verified_requests'] != decision.meta['native_searches']:
                raise ValueError('Incomplete transition-budget metering')
            return decision

    runner.MeteredBaseline = Meter
    original_score(channel, arm, threads)


def save(path, data):
    original_write(path, dict(data, policy_manifest_sha256=runner.sha(SOURCE),
                              model_sha256=runner.sha(Path(os.environ['GKMS_UINET_MODEL']))))


def one(job):
    runner.PLAN, runner.DIGEST = PANEL, PANEL_HASH
    runner.scorer, runner.write = score, save
    return runner.play(job)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--shard',choices=['even','odd','all'],required=True)
    parser.add_argument('--workers',type=int,default=3,choices=range(1,4))
    parser.add_argument('--seal',action='store_true')
    args = parser.parse_args()
    seal()
    if args.seal:
        return
    plan = json.loads(PANEL.read_bytes())
    specs = [(q,slot,arm,'wall',2,out)
             for slot in range(4)
             for i,q in enumerate(plan['questions'])
             if args.shard=='all' or i%2 == int(args.shard=='odd')
             for k in range(3)
             for arm in [ARMS[(i+slot+k)%3]]
             if not (out/'wall'/arm/q['id']/f'{slot}.json').exists()]
    print('jobs',len(specs),'host shard',args.shard,flush=True)
    with ProcessPoolExecutor(max_workers=args.workers,mp_context=mp.get_context('spawn')) as pool:
        waiting={pool.submit(one,s):s for s in specs}
        for future in as_completed(waiting):
            path, score = future.result()
            print('finished', path, score, flush=True)


if __name__=='__main__':
    main()
