"""Score frozen first actions and public continuation policies on independent conditional decks."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import random
import sys
import time

from gap_panel import HERE, WORK, read, sha

STUDY=HERE.parent
sys.path[:0]=[str(STUDY/'learn'),str(STUDY/'planner'),str(WORK/'gkbench-six-20261201/fairjudge'),
              str(WORK/'gkbench-p3-full-20261201')]
import fairjudge as fj
import order_audit
from public_policy import PublicPolicy
from options import card_features, _spec

PANEL=HERE/'panel.json'
PANEL_SHA='a9baec432e6c2e842ad630d7961259537a899e1e3d233307ed1b78e1dd291cca'
DOMAINS={'select':4,'test':8}
POLICIES={}
def uid(a): return json.dumps(a,separators=(',',':'))
def semantic(obs,a):
    if a[0]=='play': return obs['hand'][a[1]]['id']
    if a[0]=='drink': return str(obs['drinks'][a[1]])
    return a[0]
def state_key(obs):
    return json.dumps(obs,ensure_ascii=False,sort_keys=True,separators=(',',':'))

def setup(mode):
    from gkbench import engine
    from npc_runtime import install
    engine.setup()
    assert engine.provenance()['rules_version']==67
    install()
    if mode not in POLICIES: POLICIES[mode]=PublicPolicy(mode=mode,threads=1)

def choose_prepare(obs,rank):
    cards=[]
    for j,a in enumerate(rank):
        if a[0]!='play': continue
        f=card_features(_spec(obs['hand'][a[1]]))
        if f.setup>0:
            cards.append((-f.setup,f.immediate,semantic(obs,a),j,a))
    return (min(cards)[-1],True) if cards else (rank[0],False)

def take_action(battle,initial_i,root,policy,cache):
    # Battle.step updates the public cards-played list, turn, and spent drink slots identically to the referee.
    before=battle.score
    assert root in list(map(tuple,battle.legal()))
    battle.step(root)
    first_delta=battle.score-before
    steps=1
    first_follow=None
    while not battle.finished:
        obs=battle.obs()
        obs['i']=initial_i+steps
        legal=tuple(map(tuple,obs['legal']))
        if len(legal)==1:
            act=legal[0]
        else:
            key=state_key(obs)
            act=cache.get(key)
            if act is None:
                act=policy.act(obs)
                cache[key]=act
            if first_follow is None:
                first_follow=[sorted(card['id'] for card in obs['hand']),semantic(obs,act)]
        assert act in legal and steps<1024
        battle.step(act)
        steps+=1
    return {'score':int(battle.score),'steps':steps,'immediate':first_delta,'first_follow':first_follow}

def execute(item,mode):
    setup('old')
    old=POLICIES['old']
    if mode=='new':setup('new')
    path=WORK/item['receipt']
    assert sha(path)==item['receipt_sha']
    doc=read(path)
    ix=item['index']
    ref=fj.rebuild(doc,ix)
    obs=ref.obs()
    key=f"{item['id']}.{item['slot']}.{ix}"
    flags=order_audit.audit_game(str(path),{ix},'public-continuation-gaps-order-'+key)[ix]
    fj._PINS={key:[(x['number'],x['end']) for x in flags['cards'] if x['pinned']]}
    ranked=old.rank(obs)
    setup_act,is_setup=choose_prepare(obs,ranked)
    archive=doc['moves'][ix]
    menu=[tuple(a) for a,v in archive['metrics']['root_values']]
    winner=tuple(archive['action'])
    assert winner in menu and set(menu)<=set(ranked)
    meta=dict(**item,key=key,rank=ranked,setup=setup_act,resource=is_setup,menu=menu,actual=winner,
              names={uid(a):semantic(obs,a) for a in ranked},pinned=len(fj._PINS[key]),
              flagged=flags['flagged'],public_fingerprint=hashlib.sha256(state_key(obs).encode()).hexdigest())
    plans=[]
    if mode=='plans':
        from blind import fixed_return
        from conditional import Plain, propose, rollout
        from ghl_fan_budget import decision_seed,canonical_world
        scrub=ref.sample_world(random.Random('pubcont-gap-plan-proposal-v1/'+key))
        plans=propose(canonical_world(scrub,decision_seed(obs)),obs,old,stats=Counter())
        # Only consider moves actually distilled from a proposed path.
        plans=[p for p in plans if getattr(p,'rules',None)]
        meta['plans']=[dict(root=p.root,structure=str(p.rules)) for p in plans]
    results=[];cache={}
    start=time.process_time()
    for domain,count in DOMAINS.items():
        for j in range(count):
            r=fj.sampled_deck(ref,key,j,'public-gaps-r67-'+domain+'-v1')
            entry=dict(domain=domain,j=j,deck=fj.deck_hash(r),scores={})
            if mode=='plans':
                for i,p in enumerate(plans):
                    physical=Counter()
                    val=rollout(r.battle.session,obs,p,old,stats=physical,cache=cache)
                    fixed=fixed_return(r.battle.session,obs,p,old,cache)
                    score_row=dict(score=int(val),fixed_response=fixed,events=dict(physical))
                    if j==0:
                        score_row['plain_check']=rollout(r.battle.session,obs,Plain(p.root),old,cache=cache)
                    entry['scores'][str(i)]=score_row
            else:
                roots=ranked if mode=='old' else [setup_act]
                for act in roots:
                    entry['scores'][uid(act)]=take_action(r.battle.clone(),ix,act,POLICIES[mode],cache)
            results.append(entry)
    out=dict(meta=meta,mode=mode,rows=results,cpu=time.process_time()-start)
    dest=HERE/'rows'/mode/(key+'.json')
    dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=dest.with_suffix('.tmp')
    tmp.write_text(json.dumps(out,ensure_ascii=False,separators=(',',':'))+'\n')
    tmp.replace(dest)
    return key

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['old','new','plans'])
    ap.add_argument('--workers',type=int,default=2)
    args=ap.parse_args()
    assert sha(PANEL)==PANEL_SHA
    cases=read(PANEL)['states']
    pending=[r for r in cases if not (HERE/'rows'/args.mode/(f"{r['id']}.{r['slot']}.{r['index']}.json")).exists()]
    if pending:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures=[pool.submit(execute,item,args.mode) for item in pending]
            for f in as_completed(futures):print(args.mode,f.result(),flush=True)
if __name__=='__main__':main()
