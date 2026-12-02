from concurrent.futures import ProcessPoolExecutor,as_completed
import hashlib
import json
from pathlib import Path
import sys
import time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import run as gap
from gap_panel import read,sha
from fairjudge import sampled_deck
import fairjudge as fj
import order_audit
def task(case):
    gap.setup('old')
    pi=gap.POLICIES['old']
    path=gap.WORK/case['receipt']
    assert sha(path)==case['receipt_sha']
    receipt=read(path)
    ix=case['index']; tag=f"{case['id']}.{case['slot']}.{ix}"
    r=fj.rebuild(receipt,ix)
    original=read(HERE.parent/'rows'/'old'/(tag+'.json'))['meta']
    assert original['public_fingerprint']==hashlib.sha256(gap.state_key(r.obs()).encode()).hexdigest()
    flags=order_audit.audit_game(str(path),{ix},'public-continuation-gaps-order-'+tag)[ix]
    fj._PINS={tag:[(x['number'],x['end']) for x in flags['cards'] if x['pinned']]}
    rank=list(map(tuple,original['rank']))
    cache={};out=[];start=time.process_time()
    for domain,n in [('choose',32),('score',16)]:
        for j in range(n):
            fresh=sampled_deck(r,tag,j,'public-gap-precision-20261202-v1/'+domain)
            values=[]
            for a in rank:values.append(gap.take_action(fresh.battle.clone(),ix,a,pi,cache)['score'])
            out.append(dict(domain=domain,j=j,scores=values,hash=fj.deck_hash(fresh)))
    loc=HERE/'rows';loc.mkdir(exist_ok=True)
    (loc/(tag+'.json')).write_text(json.dumps(dict(tag=tag,family=case['family'],specialty=case['specialty'],rank=rank,menu=original['menu'],actual=original['actual'],worlds=out,cpu=time.process_time()-start),separators=(',',':'))+'\n')
    return tag
if __name__=='__main__':
    cases=read(HERE.parent/'panel.json')['states']
    with ProcessPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(task,c) for c in cases if not (HERE/'rows'/(f"{c['id']}.{c['slot']}.{c['index']}.json")).exists()]
        for f in as_completed(futures):print(f.result(),flush=True)
