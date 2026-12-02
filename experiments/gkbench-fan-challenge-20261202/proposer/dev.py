"""Development games, independently replayed on the original FanBudget primary panel."""
import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from multiprocessing import get_context
from challenger import WORK, HERE
sys.path.insert(0,str(WORK/'gkbench-p4-20261201/bench'))
import runner
ORIGINAL = runner.scorer
PANEL = WORK/'gkbench-six-20261201/bench/panel.json'
def score(pipe,arm,threads):
    import time
    from challenger import Challenger
    class Meter(Challenger):
        def decide(self,ctx):
            t=time.process_time()
            d=super().decide(ctx)
            d.meta['policy_cpu_seconds']=time.process_time()-t
            return d
    runner.MeteredBaseline=Meter
    return ORIGINAL(pipe,arm,threads)
def run(q,slot):
    runner.PLAN=PANEL
    runner.DIGEST=runner.sha(PANEL)
    runner.scorer=score
    path,points=runner.play((q,slot,'proposal','wall',2,HERE/'receipts'))
    doc=json.loads(path.read_bytes()) if isinstance(path,Path) else json.loads(Path(path).read_bytes())
    old=json.loads((WORK/'gkbench-six-20261201/headroom/receipts/primary/wall/A-fan_budget'/q['id']/f'{slot}.json').read_bytes())
    args=[q['id'],q['specialty'],slot,points,old['score'],sum(m['metrics'].get('proposer_changed',0) for m in doc['moves']),sum(m['metrics'].get('proposer_evaluated',0) for m in doc['moves'])]
    return args
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--count',type=int,default=24); ns=a.parse_args()
    qs=json.loads(PANEL.read_bytes())['questions']
    with ProcessPoolExecutor(max_workers=2,mp_context=get_context('spawn')) as ex:
        fs=[ex.submit(run,qs[j],0) for j in sorted(range(len(qs)),key=lambda i:(i%4,i))[:ns.count] if not (HERE/'receipts/wall/proposal'/qs[j]['id']/'0.json').exists()]
        for f in as_completed(fs):print(f.result(),flush=True)
