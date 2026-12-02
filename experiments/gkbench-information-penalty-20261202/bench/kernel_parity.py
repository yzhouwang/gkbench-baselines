"""Pre-holdout independent reference for a forced root and its complete GNRPA continuation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
for p in [HERE.parent/"native",HERE.parent/"value",ROOT/'gkbench-p3-full-20261201',ROOT/'gkbench-baselines-release/algorithms']:
    sys.path.insert(0,str(p))

def read(path):
    return json.loads(path.read_bytes())

def scenarios():
    from gkbench.referee import Referee
    from ghl_p3 import canonical_world,decision_seed
    from uinet.teacher import Teacher
    archived=ROOT/'gkbench-replan-ablation-20261202/games'
    old=read(archived/'panel.json')['questions']
    excluded={q['family'] for q in read(HERE/'panel.json')['questions']}
    for q in old[::2]:
        assert q['family'] not in excluded
        rec=read(archived/'receipts/wall/F'/q['id']/'1.json')
        ref=Referee(read(ROOT/'gkbench-p3-full-20261201/questions'/(q['id']+'.json')),rec['seed'])
        eligible={0,len(rec['moves'])//2,len(rec['moves'])-1}
        for idx,m in enumerate(rec['moves']):
            if idx in eligible:
                obs=ref.obs()
                seed=decision_seed(obs);canonical=canonical_world(ref.sample_world(random.Random(seed)),seed)
                teacher=Teacher(worlds=1,transitions=2500,mode='ui')
                rng=random.Random(seed)
                for world_idx in range(2):
                    w=teacher._world(canonical,rng.getrandbits(32) or 1,rng.getrandbits(32))
                    yield (q['id'],idx,world_idx),canonical,w,obs
            ref.step(tuple(m['action']))


def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['reference','check']);args=p.parse_args()
    from gkbench import engine
    from npc_runtime import install
    engine.setup();install()
    from uinet.teacher import search
    from uinet import engine as ue
    ns=search();rows=[]
    if args.mode=='check':
        from penalty_native import Prepared
        from card_value import weights,scale
    for key,canon,w,obs in scenarios():
        if args.mode=='check':
            off=Prepared(canon,weights(),False,2500,scale=scale(obs))
            onzero=Prepared(canon,{},True,2500,scale=1.)
            on=Prepared(canon,weights(),True,2500,scale=scale(obs))
        for act in list(map(tuple,obs['legal'])):
            seed=182+key[2]
            if args.mode=='reference':
                c=w.clone();c.step(act,observe=False)
                if c.finished:
                    raw=int(c.state.score);returncode=0;exp=0
                else:
                    _,s=ns.policy_search(c,transitions=2500,seed=seed,prior=ue.prior(),stabilization=3)
                    raw=s['best_score'];returncode=s['status'];exp=s['expansions']
                rows.append(dict(key=key,action=act,status=returncode,raw=raw,terminal=c.finished,expansions=exp))
            else:
                d=off.score(w.clone(),act,seed);z=onzero.score(w.clone(),act,seed);u=on.score(w.clone(),act,seed)
                rows.append(dict(key=key,action=act,off=d,on_zero=z,on=u))
    target=HERE/('parity-reference.json' if args.mode=='reference' else 'parity-audit.json')
    result=dict(source_sha=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                kernel_sha=hashlib.sha256(Path(os.environ['GKMSCLIGPU_LIB']).read_bytes()).hexdigest(),
                count=len(rows),rows=rows)
    if args.mode=='check':
        ref=read(HERE/'parity-reference.json');assert len(ref['rows'])==len(rows)
        checked=flags=term=0;max_err=0.;nonzero=0;events=0;refusals=0;errors=[]
        for r,new in zip(ref['rows'],rows):
            assert tuple(r['key'])==new['key'] and tuple(r['action'])==new['action']
            d,z,u=new['off'],new['on_zero'],new['on']
            if r['status'] or d['status'] or z['status']:
                refusals+=1
                if r['status']!=d['status'] or d['status']!=z['status']:errors.append((r['key'],r['action'],'status'))
                continue
            for variant in (d,z):
                err=max(abs(variant['value']-r['raw']),abs(variant['raw']-r['raw']))
                max_err=max(max_err,err)
                if err>1e-9:errors.append((r['key'],r['action'],r['raw'],variant['value'],variant['raw']))
            term+=r['terminal'];checked+=1;flags+=int(d['expansions']!=r['expansions'])
            if not u['status']:
                nonzero+=int(abs(u['raw']-u['value'])>1e-10)
                events+=u['events']
        result.update(checked=checked,terminal=term,max_abs_error=max_err,status_refusals=refusals,
                      reference_expansion_count_differences=flags,errors=errors,nonzero_penalized_best_paths=nonzero,
                      penalized_winning_path_events=events)
    target.write_text(json.dumps(result,indent=2)+'\n')
    print({k:v for k,v in result.items() if k not in ['rows','source_sha','kernel_sha']})
    if result.get('errors'):raise ValueError('Zero-penalty score parity failed')


if __name__=='__main__':main()
