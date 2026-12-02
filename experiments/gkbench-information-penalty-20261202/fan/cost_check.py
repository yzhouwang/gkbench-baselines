"""Counterbalanced same-host compute measurement, with deep audits disabled while timing."""
from collections import Counter
import json
from pathlib import Path
import random
import time
from types import SimpleNamespace
from parity import read,scenarios,ROOT,engine,install,Referee,FanBudget,FanPriceOff,FanPriceOn,HERE

def main():
    engine.setup();install()
    algos={'release':FanBudget(threads=2),'off':FanPriceOff(threads=2),'on':FanPriceOn(threads=2)}
    costs=Counter();rows=[]
    for j,(q,r,i) in enumerate(scenarios()):
        ref=Referee(read(ROOT/'gkbench-p3-full-20261201/questions'/f"{q['id']}.json"),r['seed'])
        for x in r['moves'][:i]:ref.step(tuple(x['action']))
        obs=ref.obs()
        w=ref.sample_world(random.Random(f"direct-fan-audit/{q['id']}/{i}"))
        bank=128 if j in (1,3,5) else r['moves'][i]['metrics'].get('initial_credit',0)
        order=['release','on','off'];order=order[j%3:]+order[:j%3]
        rowscreen=[]
        for tags in (order,list(reversed(order))):
            for tag in tags:
                algo=algos[tag];algo.bank=bank
                ctx=SimpleNamespace(obs=obs,worlds=lambda n:[w.clone()] if n==1 else [],deadline=None,budget=0.,record_incumbent=lambda a:None)
                start=time.process_time();wall=time.monotonic()
                dec=algo.decide(ctx)
                cpu=time.process_time()-start;duration=time.monotonic()-wall
                rowscreen.append(dict(arm=tag,cpu=cpu,wall=duration,action=dec.action,values=dec.meta['root_values']))
                costs[tag]+=cpu
        for tag in algos:
            z=[v for v in rowscreen if v['arm']==tag];assert z[0]['action']==z[1]['action'] and z[0]['values']==z[1]['values']
        rows.append(dict(id=q['id'],rows=rowscreen))
    output=dict(cpu=dict(costs),on_off=costs['on']/costs['off'],on_release=costs['on']/costs['release'],rows=rows)
    (HERE/'cost.json').write_text(json.dumps(output,indent=2)+'\n')
    print(output['cpu'],output['on_off'],output['on_release'])
if __name__=='__main__': main()
