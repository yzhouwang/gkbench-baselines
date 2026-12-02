"""Gate direct FanBudget study on archived screens only."""
import argparse
import hashlib
import json
from pathlib import Path
import random
from types import SimpleNamespace
import sys
import time
from collections import Counter

HERE=Path(__file__).resolve().parent; STUDY=HERE.parent; ROOT=STUDY.parent
sys.path[:0]=[str(STUDY),str(ROOT/'gkbench-p3-full-20261201')]
from fan_price import FanPriceOff,FanPriceOn
from ghl_fan_budget import FanBudget
from calibrate import scenarios,read
from gkbench import engine
from gkbench.referee import Referee
from npc_runtime import install

def main():
    p=argparse.ArgumentParser();p.add_argument('--limit',type=int,default=10);a=p.parse_args()
    engine.setup();install()
    fan,off,on=FanBudget(threads=2),FanPriceOff(threads=2),FanPriceOn(threads=2)
    rows=[]
    for j,(q,r,i) in enumerate(scenarios()[:a.limit]):
        config=read(ROOT/'gkbench-p3-full-20261201/questions'/f"{q['id']}.json")
        ref=Referee(config,r['seed'])
        for x in r['moves'][:i]:ref.step(tuple(x['action']))
        obs=ref.obs()
        w=ref.sample_world(random.Random(f"direct-fan-audit/{q['id']}/{i}"))
        original=r['moves'][i]['metrics'];bank=original.get('initial_credit',0)
        if j in (1,3,5):bank=128   # Deliberately exercise expanded EB paths where entropy allows.
        out={};audits=[]
        for tag,algo in [('off',off),('baseline',fan),('on',on)]:
            algo.bank=bank
            if tag=='on' and j<3:algo.audit=audits
            elif hasattr(algo,'audit'):del algo.audit
            ctx=SimpleNamespace(obs=obs,worlds=lambda n:[w.clone()] if n==1 else [],deadline=None,budget=0.,
                                record_incumbent=lambda a:None)
            start=time.process_time()
            dec=algo.decide(ctx)
            out[tag]={'action':list(dec.action),'stats':dict(dec.meta),'cpu':time.process_time()-start}
        base,zz=out['baseline'],out['off']
        assert zz['action']==base['action']
        assert {k:v for k,v in zz['stats'].items() if k!='info_price'}==base['stats'],(base,zz)
        rows.append(dict(key=q['id'],index=i,initial_bank=bank,arms=out,
                         price_route_audits=len(audits),route_checks_with_events=sum(y[2]>0 for y in audits)))
        print(q['id'],len(audits),out['on']['stats']['info_price'],flush=True)
    report={'screens':len(rows),'action_value_meta_equal':len(rows),'rows':rows,
            'audited_proposals':sum(r['price_route_audits'] for r in rows),
            'audited_proposals_priced':sum(r['route_checks_with_events'] for r in rows),
            'changed_actions_on':sum(r['arms']['off']['action']!=r['arms']['on']['action'] for r in rows)}
    (HERE/'parity.json').write_text(json.dumps(report,indent=2)+'\n')
    print({k:v for k,v in report.items() if k!='rows'})
if __name__=='__main__':main()
