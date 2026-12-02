"""Terminal-score examples for all alternative physical cards on three fixed training screens."""
from collections import Counter
from pathlib import Path
import json
from generate import HERE,ROOT,read,enc,digest,config,init,policy,instrument
from gkbench.referee import Referee

def run():
    init()
    qlist=read(HERE/'manifest.json')['questions'];out={}
    for plan in ['PLAN1','PLAN2','PLAN3']:
        ranked=sorted([q for q in qlist if q['plan']==plan and q['split']=='fit'],
                      key=lambda q:digest(('fixed-screen-draw-example-v1/'+q['id']).encode()))
        for q in ranked:
            data=read(HERE/'games'/q['family']/'0.json')
            b=Referee(config(q['id']),data['seed']).battle
            for a in map(tuple,data['moves_a']):
                obs,forced=policy(b);assert forced==a
                checkpoint=b.clone();w=instrument(b,a)
                n,k=w.n,w.k
                # Screen selection only uses physical stock composition, size, plan and public-policy roll-in.
                if not n or len({(w.id[j],w.up[j]) for j in [0,*range(k,n)]})<4:continue
                strings=b.session._round.strings;cases=[]
                for pos in [0,*range(k,n)]:
                    c=checkpoint.clone();cw=instrument(c,a,(0,pos) if pos else None)
                    assert cw.rng_before==w.rng_before and list(cw.before[:n])==list(w.before[:n])
                    while not c.finished:
                        _,pick=policy(c);c.step(pick)
                    cases.append(dict(outside=pos,card=strings[w.id[pos]],upgrade=w.up[pos],score=c.score))
                assert cases[0]['score']==data['score_a']
                out[plan]=dict(question=q['id'],family=q['family'],seed=data['seed'],collection=q['collection'],
                               screen=digest(enc(obs)),turn=obs['exam']['turn'],limit=obs['exam']['limit'],
                               index=checkpoint.steps,forced=list(a),n=n,k=k,inside=0,alternatives=cases)
                break
            if plan in out:break
        assert plan in out
    (HERE/'fixed-screens.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
    for plan,r in out.items():
        print(plan,r['question'],r['turn'],r['n'],len(r['alternatives']),min(a['score'] for a in r['alternatives']),max(a['score'] for a in r['alternatives']))
if __name__=='__main__':run()
