"""Compare one-shot intervention and FanBudget on two fresh deals from the 24 training families."""
import hashlib
import json
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from multiprocessing import get_context
from pathlib import Path
from time import process_time
from challenger import WORK, HERE
sys.path.insert(0,str(WORK/'gkbench-p4-20261201/bench'))
import runner
ORIGINAL=runner.scorer
PANEL=HERE/'holdseed-panel.json'
BASE=WORK/'gkbench-six-20261201/bench/panel.json'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def prep():
    p=json.loads(BASE.read_bytes())
    for q in p['questions']:
        q['seeds']=[int.from_bytes(hashlib.sha256(f'one-intervention-dec02-fresh:{q["id"]}:{i}'.encode()).digest()[:4],'big') for i in range(2)]
    if not PANEL.exists(): PANEL.write_text(json.dumps(p,indent=2))
    assert json.loads(PANEL.read_bytes())==p
    files=[PANEL,HERE/'challenger.py',HERE/'once.py',HERE/'weights.json',HERE/'holdseed.py']
    freeze={f.name:sha(f) for f in files}
    fz=HERE/'holdseed-freeze.json'
    if not fz.exists():fz.write_text(json.dumps(freeze,indent=2))
    assert json.loads(fz.read_bytes())==freeze
def score(pipe,arm,threads):
    from challenger import FanBudget
    from once import SingleIntervention
    cls=SingleIntervention if arm=='once' else FanBudget
    class Meter(cls):
        def decide(self,ctx):
            t=process_time()
            ans=super().decide(ctx)
            ans.meta['policy_cpu_seconds']=process_time()-t
            return ans
    runner.MeteredBaseline=Meter
    return ORIGINAL(pipe,arm,threads)
def one(job):
    q,slot,arms=job;runner.PLAN=PANEL;runner.DIGEST=sha(PANEL);runner.scorer=score
    for arm in arms:
        if not (HERE/'holdseed/wall'/arm/q['id']/f'{slot}.json').exists():
            runner.play((q,slot,arm,'wall',2,HERE/'holdseed'))
    print(q['id'],slot,flush=True)
if __name__=='__main__':
    prep()
    qs=json.loads(PANEL.read_bytes())['questions']
    with ProcessPoolExecutor(max_workers=2,mp_context=get_context('spawn')) as ex:
        fs=[ex.submit(one,(q,i,['once','fan'] if (i+j)%2 else ['fan','once'])) for i in range(2) for j,q in enumerate(qs)]
        for f in as_completed(fs):f.result()
