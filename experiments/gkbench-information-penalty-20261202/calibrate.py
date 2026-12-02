"""Calibrate native compute on archived screens. No test panel outcomes are read."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import statistics
import sys
import time
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0,str(ROOT/'gkbench-p3-full-20261201'))
from gkbench.referee import Referee
from gkbench import engine
from npc_runtime import install
from penalty_policy import PenaltyOn,PenaltyOff,WORLDS,TRANSITIONS

def read(p):
    return json.loads(p.read_bytes())

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def scenarios():
    old=ROOT/'gkbench-replan-ablation-20261202/games'
    exclude={q['family'] for q in read(HERE/'bench/panel.json')['questions']}
    scenarios=[]
    for order,q in enumerate(read(old/'panel.json')['questions']):
        assert q['family'] not in exclude
        p=old/'receipts/wall/F'/q['id']/'1.json'
        receipt=read(p)
        assert q['seeds'][1]==receipt['seed']
        candidates=[i for i,r in enumerate(receipt['moves']) if r['metrics'].get('legal_count',0)>2]
        if not candidates:continue
        frac=(.25,.50,.75)[order%3]
        i=candidates[int(frac*(len(candidates)-1))]
        scenarios.append((q,receipt,i))
    return scenarios

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--repeat',type=int,default=2)
    ap.add_argument('--off-cap',type=int,default=TRANSITIONS)
    ap.add_argument('--out',type=Path,default=HERE/'calibration.json')
    ap.add_argument('--limit',type=int)
    args=ap.parse_args()
    engine.setup();install()
    on,off=PenaltyOn(),PenaltyOff()
    off.transitions=args.off_cap
    results=[]
    for seq,(q,r,i) in enumerate(scenarios()[:args.limit]):
        config=read(ROOT/'gkbench-p3-full-20261201/questions'/f"{q['id']}.json")
        ref=Referee(config,r['seed'])
        for m in r['moves'][:i]:ref.step(tuple(m['action']))
        obs=ref.obs()
        signature=sha(json.dumps(obs,sort_keys=True).encode())
        for repeat in range(args.repeat):
            order=('on','off') if (seq+repeat)%2==0 else ('off','on')
            for tag in order:
                algo=on if tag=='on' else off
                # Prepare the judge-masked world before starting either arm's clock.
                public=ref.sample_world(random.Random(signature))
                ctx=SimpleNamespace(obs=obs,worlds=lambda n:[public.clone()] if n==1 else [],record_incumbent=lambda a:None,
                                    deadline=time.monotonic()+10.,budget=10.)
                t,c=time.monotonic(),time.process_time()
                ans=algo.decide(ctx)
                cost=time.process_time()-c;elapsed=time.monotonic()-t
                assert tuple(ans.action) in ref.legal()
                results.append(dict(id=q['id'],family=q['family'],i=i,arm=tag,repeat=repeat,seconds=elapsed,cpu=cost,
                                    action=list(ans.action),metrics=ans.meta))
        print(q['id'],i,flush=True)
    sums={tag:sum(r['cpu'] for r in results if r['arm']==tag) for tag in ('on','off')}
    groups={tag:[r for r in results if r['arm']==tag] for tag in ('on','off')}
    doc=dict(off_cap=args.off_cap,on_cap=TRANSITIONS,worlds=WORLDS,shots=results,cpu=sums,
             ratio=sums['on']/sums['off'],mean_worlds={a:statistics.mean(r['metrics']['completed_worlds'] for r in rows) for a,rows in groups.items()})
    args.out.write_text(json.dumps(doc,indent=2)+'\n')
    print({k:v for k,v in doc.items() if k!='shots'})
if __name__=='__main__':main()
