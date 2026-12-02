"""Alternating single-process timing of a refreshed nomination and stock FanBudget."""
import json
from pathlib import Path
import sys
import time
from types import SimpleNamespace

from calibrate_controllers import engine, install, restore, scrub
from controllers import build_hint, consume_hint, create_policy, replan
from ghl_fan_budget import FanBudget

HERE=Path(__file__).resolve().parent
WORK=HERE.parent
def main():
    engine.setup()
    install()
    net=create_policy(threads=2)
    anchor=FanBudget(threads=2)
    cases=json.loads((WORK/'gkbench-public-continuation-20261202/planner/setup/protocol.json').read_bytes())['cases']
    rows=[]
    for i,case in enumerate(cases):
        r=restore(case)
        obs=r.obs()
        cursor, prep=build_hint(obs,scrub(r,'dev-root'),tuple(case['prep']),policy=net,
                               deadline=time.monotonic()+10.)
        r.step(tuple(case['prep']))
        while not r.finished:
            obs=r.obs()
            hint,_=consume_hint(cursor,obs)
            if len(obs['legal'])>1:break
            r.step(tuple(obs['legal'][0]))
        if r.finished:continue
        canonical=scrub(r,'dev-replan')
        measurements={}
        for arm in (('stock','B2','B4') if i%2==0 else ('B4','B2','stock')):
            if arm=='stock':
                ctx=SimpleNamespace(obs=obs,worlds=lambda n:[canonical.clone()] if n==1 else [],
                                    deadline=time.monotonic()+10.,budget=10)
                anchor.begin(ctx)
                t,c=time.monotonic(),time.process_time()
                d=anchor.decide(ctx)
                measurements[arm]=dict(action=d.action,cpu=time.process_time()-c,
                                       wall=time.monotonic()-t,cutoff=d.meta.get('cutoff',0))
            else:
                a,meta=replan(obs,canonical,hint,'B',net,int(arm[1:]),10.)
                measurements[arm]=dict(action=a,cpu=meta['cpu'],wall=meta['wall'],completed=meta['completed_worlds'])
        rows.append(dict(q=case['id'],i=case['i'],prep=prep,arms=measurements))
        print(case['id'],{k:round(d['cpu'],3) for k,d in measurements.items()},flush=True)
    (HERE/'development-anchor.json').write_text(json.dumps({'rows':rows,'bank':0,'threads':2},indent=2)+'\n')
if __name__=='__main__':main()
