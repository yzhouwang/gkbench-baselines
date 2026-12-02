"""Run isolated practice games and freeze release and challenger dependencies by arm."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing as mp
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PREV = ROOT/'gkbench-information-penalty-20261202'
sys.path[:0]=[str(PREV/'bench'), str(HERE.parent/'model')]
import play as base

PANEL = HERE/'panel.json'
DIGEST = 'd4a738f454922eeaf102df106472e306035e2e8a5396b3772eb169bf72f16fed'
base_study = base.runner.study


class Metered(base.Metered):
    def __init__(self, arm, threads):
        if arm=='draw':
            from draw_policy import DrawValueFanBudget
            self.policy = DrawValueFanBudget(threads=threads)
        else:
            if arm in ('fan8k','fan12k'):
                from GakumasCLI.native.native_search import NativeSearch
                policy_search = NativeSearch.policy_search
                budget = 8000 if arm=='fan8k' else 12000
                def budgeted(worker, session, **kwargs):
                    if kwargs.get('transitions') != 10000:
                        raise ValueError('Unexpected release budget')
                    kwargs['transitions'] = budget
                    return policy_search(worker,session,**kwargs)
                NativeSearch.policy_search = budgeted
            elif arm!='fan':
                raise ValueError(arm)
            super().__init__('fan',threads)


def scorer(channel, arm, threads):
    base.runner.MeteredBaseline = lambda threads: Metered(arm,threads)
    base.ORIGINAL_SCORER(channel,arm,threads)


def one(job):
    base.HERE, base.STUDY, base.PANEL_SHA = HERE, PANEL, DIGEST
    base.scorer = scorer
    return base.play(job)


def seal(arm):
    assert base.runner.sha(PANEL) == DIGEST
    files=[HERE/x for x in ('panel.json','select_panel.py','design.md','run.py','env.sh')]
    files += [HERE.parent/'labels/manifest.json', PREV/'bench/play.py',base.runner.HERE/'runner.py',base.runner.HERE/'baseline.py']
    files += [ROOT/'gkbench-baselines-release/algorithms'/s for s in ('ghl_p3.py','ghl_fan_budget.py','ghl_fan_weights.json','ghl_neural_top_two.py','ghl_public_history_p3.py','ghl_uinet_prior.py')]
    if arm=='draw':
        files += [HERE.parent/'model'/s for s in ('draw_policy.py','draw-model.json')]
        files += [PREV/s for s in ('fan/fan_price.py','value/card_value.py','value/model.json','native/penalty_native.py')]
    got={str(f.relative_to(ROOT)):base.runner.sha(f) for f in files}
    got.update(engine=base.runner.sha(Path(os.environ['GKMSCLIGPU_LIB'])),onnx=base.runner.sha(Path(os.environ['GKMS_UINET_MODEL'])))
    p=HERE/f'{arm}-freeze.json'
    if p.exists(): assert base.read(p)==got
    else: base.runner.write(p,got)
    return base.runner.sha(p)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('arm', choices=('fan','draw','fan8k','fan12k'))
    parser.add_argument('--workers',type=int,default=7)
    opts=parser.parse_args()
    manifest=seal(opts.arm)
    panel=base.read(PANEL)['questions']
    labels=base.read(HERE.parent/'labels/manifest.json')['questions']
    assert not {q['family'] for q in panel}&{q['family'] for q in labels}
    assert not {s for q in panel for s in q['seeds']}&{s for q in labels for s in q['seeds']}
    out=HERE/'receipts'
    jobs=[]
    for slot in range(6):
        for row in panel:
            if not (out/'wall'/opts.arm/row['id']/f'{slot}.json').is_file() and not (HERE/'errors'/opts.arm/row['id']/f'{slot}.json').is_file():
                jobs.append(((row,slot,opts.arm,'wall',2,out),manifest))
    with ProcessPoolExecutor(opts.workers,mp_context=mp.get_context('spawn')) as pool:
        for future in as_completed([pool.submit(one,job) for job in jobs]):
            print(*future.result(),flush=True)


if __name__=='__main__':main()
