"""Paired released FanBudget and its fixed information-price adaptation."""
from concurrent.futures import ProcessPoolExecutor,as_completed
import argparse,hashlib,json,multiprocessing as mp,os,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/'bench'))
import play as base
sys.path.insert(0,str(HERE.parent/'fan'))
sys.path.insert(0,str(HERE.parent/'calibrated'))
PANEL=HERE/'panel.json'
DIGEST='b85827ef1d7c2c6fecc04c1202f2971422b0bbe69fde0367fcce06efae0b2492'
stock_read=base.runner.study
read=base.read
sha=base.runner.sha

class Metered(base.Metered):
    def __init__(self,arm,threads):
        if arm=='fan':super().__init__(arm,threads)
        elif arm=='priced':
            from calibrated_price import FanPriceCalibrated
            self.policy=FanPriceCalibrated(threads=threads)
        else:raise ValueError(arm)

def scorer(channel,arm,threads):
    base.runner.MeteredBaseline=lambda threads:Metered(arm,threads)
    base.ORIGINAL_SCORER(channel,arm,threads)

def study():return {**stock_read(),'wall_seconds_per_move':10.,'logical_limit_per_move':0}

def one(job):
    base.HERE=HERE;base.STUDY=PANEL;base.PANEL_SHA=DIGEST
    base.scorer=scorer;base.runner.study=study
    return base.play(job)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('arm',choices=('fan','priced'));ap.add_argument('--workers',type=int,default=6)
    a=ap.parse_args()
    assert sha(PANEL)==DIGEST
    deps=[HERE/p for p in ('design.md','panel.json','select_panel.py','run.py','env.sh')]
    deps += [HERE.parent/'bench/play.py',base.runner.HERE/'runner.py',base.runner.HERE/'baseline.py']
    deps += [ROOT/'gkbench-baselines-release/algorithms'/name for name in ('ghl_fan_budget.py','ghl_fan_weights.json','ghl_p3.py','ghl_neural_top_two.py','ghl_public_history_p3.py','ghl_uinet_prior.py')]
    if a.arm=='priced':
        deps += [HERE.parent/'calibrated'/x for x in ('calibrated_price.py','gate.json','gate.py')]
        deps += [HERE.parent/p for p in ('fan/fan_price.py','fan/parity.json','value/model.json','value/card_value.py','native/penalty_native.py','native/draw.h','native/build.py')]
        check=read(HERE.parent/'fan/parity.json')
        assert check.get('screens',len(check['rows']))>=4
    frozen={str(x.relative_to(ROOT)):sha(x) for x in deps}
    frozen['runtime']=sha(Path(os.environ['GKMSCLIGPU_LIB']));frozen['onnx']=sha(Path(os.environ['GKMS_UINET_MODEL']))
    f=HERE/f'{a.arm}-freeze.json'
    if f.exists():assert read(f)==frozen
    else:base.runner.write(f,frozen)
    m=sha(f);ds=HERE/'receipts';jobs=[]
    for j in range(4):
        for q in read(PANEL)['questions']:
            if not (ds/'wall'/a.arm/q['id']/f'{j}.json').exists() and not(HERE/'errors'/a.arm/q['id']/f'{j}.json').exists():
                jobs.append(((q,j,a.arm,'wall',2,ds),m))
    with ProcessPoolExecutor(a.workers,mp_context=mp.get_context('spawn')) as pool:
        for f in as_completed([pool.submit(one,j) for j in jobs]):
            print(*f.result(),flush=True)
if __name__=='__main__':main()
