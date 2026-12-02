"""Three-way paired practice games on the frozen new opening seeds."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
import importlib.util
from itertools import permutations
import multiprocessing as mp
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OLD=ROOT/'gkbench-draw-value-20261202'
PREV=ROOT/'gkbench-information-penalty-20261202'
sys.path[:0]=[str(HERE.parent/'model'),str(OLD/'model'),str(PREV/'bench')]
import play as base
PANEL=HERE/'panel.json'
DIGEST='93e58c7f90ab6f3ca6b9117492e333448de437ee15193a1dca9fb8e21c511ee7'
ARMS=('fan','draw','context')
ORDERS=list(permutations(ARMS))

class Metered(base.Metered):
    def __init__(self,arm,threads):
        if arm=='context':
            from context_policy import ContextDrawFanBudget
            self.policy=ContextDrawFanBudget(threads=threads)
        elif arm=='draw':
            from draw_policy import DrawValueFanBudget
            self.policy=DrawValueFanBudget(threads=threads)
        else:
            assert arm=='fan'
            super().__init__(arm,threads)

def scorer(channel,arm,threads):
    base.runner.MeteredBaseline=lambda threads:Metered(arm,threads)
    base.ORIGINAL_SCORER(channel,arm,threads)

def seal(arm):
    files=[HERE/s for s in ('panel.json','select_panel.py','design.md','run.py','env.sh')]
    files += [OLD/'labels/manifest.json',PREV/'bench/play.py',base.runner.HERE/'runner.py',base.runner.HERE/'baseline.py']
    files += [ROOT/'gkbench-baselines-release/algorithms'/s for s in ('ghl_p3.py','ghl_fan_budget.py','ghl_fan_weights.json','ghl_neural_top_two.py','ghl_public_history_p3.py','ghl_uinet_prior.py')]
    if arm!='fan':
        files += [OLD/'model'/s for s in ('draw_policy.py','draw-model.json')]
        files += [PREV/s for s in ('fan/fan_price.py','value/card_value.py','value/model.json','native/penalty_native.py')]
    if arm=='context':
        files += [HERE.parent/'model'/s for s in ('features.py','context_policy.py','context-model.json.gz')]
    got={str(p.relative_to(ROOT)):base.runner.sha(p) for p in files}
    got.update(engine=base.runner.sha(Path(os.environ['GKMSCLIGPU_LIB'])),onnx=base.runner.sha(Path(os.environ['GKMS_UINET_MODEL'])))
    p=HERE/f'{arm}-freeze.json'
    if p.exists():
        assert base.read(p)==got
    else:
        base.runner.write(p,got)
    return base.runner.sha(p)

def paired(job):
    q,slot,arms,hashes=job
    base.HERE,base.STUDY,base.PANEL_SHA=HERE,PANEL,DIGEST
    base.scorer=scorer
    for arm in arms:
        target=HERE/'receipts/wall'/arm/q['id']/f'{slot}.json'
        error=HERE/'errors'/arm/q['id']/f'{slot}.json'
        if target.exists():
            assert base.read(target)['manifest_sha']==hashes[arm]
            continue
        if error.exists():
            raise ValueError(str(error))
        res=base.play(((q,slot,arm,'wall',2,HERE/'receipts'),hashes[arm]))
        if res[-1]!='done':
            raise RuntimeError(str(res))
        print(*res,flush=True)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('phase',choices=('early','main'))
    ap.add_argument('--workers',default=7,type=int)
    args=ap.parse_args()
    assert base.runner.sha(PANEL)==DIGEST
    qs=base.read(PANEL)['questions']
    arms=ARMS[:2] if args.phase=='early' else ARMS
    hashes={a:seal(a) for a in arms}
    jobs=[]
    for slot in (range(2) if args.phase=='early' else [2,3,4,5,0,1]):
        for i,q in enumerate(qs):
            order=ORDERS[(i+slot)%6]
            if slot<2:
                order=(('fan','draw') if (i+slot)%2==0 else ('draw','fan')) if args.phase=='early' else ('context',)
            jobs.append((q,slot,order,hashes))
    with ProcessPoolExecutor(args.workers,mp_context=mp.get_context('spawn')) as pool:
        for f in as_completed([pool.submit(paired,j) for j in jobs]):
            f.result()

if __name__=='__main__':
    main()
