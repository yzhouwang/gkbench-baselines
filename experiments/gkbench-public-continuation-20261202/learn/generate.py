"""Forced root moves plus UINet greedy continuation evaluated on shared, independently redrawn decks."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import random
import sys
import time

import numpy as np
import public_policy as m

HERE=m.HERE
WORK=m.WORK
sys.path.insert(0,str(WORK/'gkbench-p3-full-20261201'))
sys.path.insert(0,str(WORK/'gkbench-p4-20261201/reveal/neural'))
from net import padded_feeds
from gkbench import engine
from gkbench.referee import Referee
from gkbench.worlds import sample_world
from npc_runtime import install
from functools import lru_cache

SEED_DOMAIN='public-action-return/v1'
TRAIN=WORK/'gkbench-six-20261201/bench/panel.json'
HOLDOUT=WORK/'gkbench-first-conflict-20261202/match/panel.json'
RECEIPTS=WORK/'gkbench-six-20261201/headroom/receipts/primary/wall/A-fan_budget'

def read(p):return json.loads(p.read_bytes())
def sha(s):return hashlib.sha256(s.encode()).hexdigest()

@lru_cache(maxsize=1)
def policy():
    engine.setup();install()
    assert engine.provenance()['rules_version']==67
    return m.PublicPolicy()

def batch_decisions(observations, model, counts):
    """The same released logit head as the old policy; near ties use its scalar call."""
    keys=[json.dumps(o,sort_keys=True,separators=(',',':')) for o in observations]
    lookup=dict(zip(keys,observations)); actions={}
    ordered=list(lookup)
    for k in ordered:
        if len(lookup[k]['legal'])==1:actions[k]=tuple(lookup[k]['legal'][0])
    pending=[k for k in ordered if k not in actions]
    nn=model.prior.policy
    for start in range(0,len(pending),8):
        batch=pending[start:start+8]
        xs=[nn.encode(lookup[k],nn.f) for k in batch]
        feed=padded_feeds([{i:x[i] for i in nn.inputs} for x in xs])
        z,=nn.sess.run(['logit'],feed,model.prior.run_options)
        counts['onnx_batches']+=1;counts['distinct_evaluations']+=len(batch)
        for i,k in enumerate(batch):
            legal=lookup[k]['legal'];scores=z[i,:len(legal)]
            top=np.argsort(-scores,kind='stable')[:2]
            action=tuple(legal[top[0]])
            if len(top)==2 and scores[top[0]]-scores[top[1]]<.0001:
                counts['close_ties']+=1
                action=model.act(lookup[k])
            if counts['distinct_evaluations']%31==0:
                assert action==model.act(lookup[k]),'batched/scalar mismatch'
                counts['batch_parity_checks']+=1
            actions[k]=action
    return [actions[k] for k in keys]


def returns(battle, label, model, counts):
    obs=battle.obs();legal=list(map(tuple,obs['legal']))
    logits,adv,median=model.heads(obs)
    children=[]
    for world in range(4):
        shadow=battle.clone()
        shadow.session=sample_world(battle.session,random.Random(f'{SEED_DOMAIN}/{label}/{world}'))
        assert shadow.obs()==obs
        for act in legal:
            b=shadow.clone();b.step(act);children.append(b)
    steps=0
    while True:
        active=[b for b in children if not b.finished]
        if not active:break
        if steps>=256:raise ValueError(('loop',label))
        actions=batch_decisions([b.obs() for b in active],model,counts)
        for a,b in zip(actions,active):b.step(a)
        counts['continuation_actions']+=len(active);steps+=1
    scores=np.array([b.score for b in children]).reshape(4,len(legal))
    return dict(label=label,obs=obs,legal=legal,logits=logits.tolist(),adv=adv.tolist(),median=median,scores=scores.tolist())


def case(q):
    model=policy();qid=q['id'];target=HERE/'rows'/f'{qid}.json'
    if target.exists():return qid,'existing'
    start=time.perf_counter();cpu=time.process_time();counts=Counter()
    rec=read(RECEIPTS/qid/'0.json')
    original=Referee(read(WORK/'gkbench-p3-full-20261201/questions'/f'{qid}.json'),rec['seed'])
    candidates=[i for i,x in enumerate(rec['moves']) if not x['metrics'].get('forced')]
    bins=np.array_split(candidates,3)
    picked={min(map(int,part),key=lambda k:sha(f'{SEED_DOMAIN}/{qid}/third/{i}/{k}')) for i,part in enumerate(bins)}
    rows=[]
    for i,move in enumerate(rec['moves']):
        if i in picked:
            b=original.battle;prefix=f'{qid}/{i}';obs=b.obs();actions=list(map(tuple,obs['legal']))
            rows.append(returns(b,prefix+'/natural',model,counts))
            setup=[(a,m.card_attrs(obs,a)[2]) for a in actions if a[0]=='play']
            if setup:
                best=max(v for a,v in setup)
                if best>0:
                    candidate=next(a for a,v in setup if v==best)
                    child=b.clone();child.step(candidate)
                    if not child.finished and len(child.legal())>1:
                        row=returns(child,prefix+'/after-setup',model,counts)
                        row['setup_action']=candidate
                        row['old_would_setup']=candidate==model.act(obs)
                        row['trajectory_would_setup']=candidate==tuple(move['action'])
                        rows.append(row)
        if i==max(picked):break
        original.step(move['action'])
    doc=dict(question=qid,family=q['family'],specialty=q['specialty'],rows=rows,stats=counts,
             cpu=time.process_time()-cpu,wall=time.perf_counter()-start)
    target.write_text(json.dumps(doc,separators=(',',':'))+'\n')
    return qid,len(rows),round(doc['wall'],1)

def main():
    (HERE/'rows').mkdir(exist_ok=True)
    panel=read(TRAIN)['questions']; excluded={q['family'] for q in read(HOLDOUT)['questions']}
    assert not any(q['family'] in excluded for q in panel)
    plan=dict(schema=1,train=[(q['id'],q['family']) for q in panel],heldout=sorted(excluded),common_worlds=4,seed_domain=SEED_DOMAIN,
              selection='One frozen baseline trajectory per training family; one hash-selected nonforced decision per third. Also visit next public decision after an available printed resource-setup card. Four shared conditional worlds per feasible move and complete old UINet continuation.')
    path=HERE/'plan.json'
    if path.exists():assert read(path)==json.loads(json.dumps(plan))
    else:path.write_text(json.dumps(plan,indent=2)+'\n')
    with ProcessPoolExecutor(max_workers=2) as pool:
        jobs={pool.submit(case,q):q for q in panel}
        for f in as_completed(jobs):print(f.result(),flush=True)
if __name__=='__main__':main()
