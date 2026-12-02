"""Reference receipts under the original accelerated binary, independent of price code."""
import json
from pathlib import Path
import random
import sys
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent;STUDY=HERE.parent;ROOT=STUDY.parent
sys.path[:0]=[str(STUDY),str(ROOT/'gkbench-baselines-release/algorithms'),str(ROOT/'gkbench-p3-full-20261201')]
from calibrate import read,scenarios
from gkbench import engine
from gkbench.referee import Referee
from npc_runtime import install
from ghl_fan_budget import FanBudget
def main():
    engine.setup();install();algo=FanBudget(threads=2)
    rows=[]
    for j,(q,r,i) in enumerate(scenarios()):
        cfg=read(ROOT/'gkbench-p3-full-20261201/questions'/f"{q['id']}.json")
        ref=Referee(cfg,r['seed'])
        for x in r['moves'][:i]:ref.step(tuple(x['action']))
        obs=ref.obs();w=ref.sample_world(random.Random(f"direct-fan-audit/{q['id']}/{i}"))
        algo.bank=128 if j in (1,3,5) else r['moves'][i]['metrics'].get('initial_credit',0)
        ctx=SimpleNamespace(obs=obs,worlds=lambda n:[w.clone()] if n==1 else [],deadline=None,budget=0.,
                            record_incumbent=lambda a:None)
        z=algo.decide(ctx)
        rows.append(dict(id=q['id'],index=i,action=list(z.action),stats=z.meta))
    from hashlib import sha256
    kernel=Path(str(engine.native()[0].lib._name))
    assert kernel.name=='libgkmscore-memo.dylib',kernel
    (HERE/'release-reference.json').write_text(json.dumps(dict(rows=rows,kernel_sha=sha256(kernel.read_bytes()).hexdigest()),indent=2)+'\n')
if __name__=='__main__':main()
