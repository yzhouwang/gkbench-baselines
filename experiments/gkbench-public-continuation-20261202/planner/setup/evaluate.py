"""Four matched interventions on each independently resampled conditional deal; no adaptive policy selection."""
from collections import Counter
import argparse
from dataclasses import asdict
import json
import math
import random
from statistics import mean
import time

from setup_cases import HERE, WS, read, h, case_key, restore, PublicPolicy, engine, install
from conditional import (Plain, propose, canonical_world, decision_seed, world_stream, battle_view,
                         view, Cursor, FOLLOWUPS, public_action, intent, hand)


def describe(obs,a):
    k=a[0]; arg=obs['hand'][a[1]] if k=='play' else obs['drinks'][a[1]] if k=='drink' else None
    return dict(kind=k,slot=None if k=='end' else a[1],item=arg)


def run_one(w, obs, plan, policy, cache):
    b=battle_view(w.clone(),obs); cur=Cursor(plan,obs); stats=Counter()
    before=obs['num']['score'];b.step(plan.root)
    immediate=b.score-before;trace=[]
    while not b.finished:
        child=view(b);n=cur.depth
        if n<FOLLOWUPS:
            new_hand=bool(Counter(hand(child))-Counter(cur.previous_hand))
            hit_before=stats['option_hits'];unseen_before=stats['unseen_hand_hits']
            act=cur.next(child,stats)
            via=act is not None
            if act is None:act=public_action(child,policy,cache,stats)
            default=public_action(child,policy,cache,stats)
            trace.append(dict(turn=child['exam']['turn'],observed=[c['id'] for c in child['hand']],
                              newly_seen=new_hand,matched=via,unseen_source_hand=stats['unseen_hand_hits']>unseen_before,
                              action=describe(child,act),fallback=describe(child,default),different=act!=default))
        else:act=public_action(child,policy,cache,stats)
        b.step(act)
    return dict(terminal=b.score,immediate=immediate,followups=trace,stats=stats)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--policy',choices=['old','new'],default='old')
    mode=parser.parse_args().policy
    engine.setup();install();policy=PublicPolicy(mode=mode,threads=1)
    original=PublicPolicy(mode='old',threads=1) if mode=='new' else policy
    protocol=read(HERE/'protocol.json')
    for c in protocol['cases']:
        folder='rows' if mode=='old' else 'rows-new'
        out=HERE/folder/(case_key(c).replace('/','-')+'.json')
        if out.exists():continue
        start=time.perf_counter();cpu=time.process_time()
        ref=restore(c);obs=ref.obs();ranked=original.rank(obs)
        scrub=ref.sample_world(random.Random(h('forced-setup/scrub/'+case_key(c))))
        canon=canonical_world(scrub,decision_seed(obs))
        assert view(battle_view(canon.clone(),obs))==obs
        plans={};stats=Counter()
        for role in ['prep','cash']:
            root=tuple(c[role]);ranking=[root]+[a for a in ranked if a!=root]
            candidates=propose(canon,obs,original,stats,ranking=ranking)
            plans[role+'_plain']=Plain(root)
            plans[role+'_plan']=next((a for a in candidates if a.root==root and a.rules),Plain(root))
        rows=[]
        for i,w in enumerate(world_stream(canon,obs,protocol['scoring_domain'],protocol['nworlds'])):
            cache={};scores={}
            for k,p in plans.items():
                scores[k]=run_one(w,obs,p,policy,cache)
            assert scores['prep_plain']['immediate']==scores['prep_plan']['immediate']
            assert scores['cash_plain']['immediate']==scores['cash_plan']['immediate']
            rows.append(dict(index=i,**scores))
        doc=dict(case=c,ranked=[describe(obs,a) for a in ranked],rules={k:len(p.rules) for k,p in plans.items()},
                 proposal_stats=stats,scope_sha256=h((HERE/'protocol.json').read_text()),public_tail=mode,
                 frozen_plans={k:asdict(p) for k,p in plans.items()},worlds=rows,
                 wall=time.perf_counter()-start,cpu=time.process_time()-cpu)
        out.parent.mkdir(parents=True,exist_ok=True);temp=out.with_suffix('.tmp')
        temp.write_text(json.dumps(doc,ensure_ascii=False,indent=1)+'\n');temp.replace(out)
        print(case_key(c),len(rows),round(doc['wall'],1),flush=True)

if __name__=='__main__':main()
