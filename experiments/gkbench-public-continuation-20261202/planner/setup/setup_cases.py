"""Freeze eligible setup/cash pairs without reading simulated or actual subsequent payoffs."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
STUDY=HERE.parents[1]
WS=STUDY.parent
MATCH=WS/'gkbench-first-conflict-20261202/match'
sys.path[:0]=[str(STUDY/'learn'),str(HERE.parent),str(WS/'gkbench-p3-full-20261201')]
from public_policy import PublicPolicy
from options import _spec, card_features
from conditional import card_key
from gkbench import engine
from gkbench.referee import Referee
from npc_runtime import install

def read(p):return json.loads(p.read_bytes())

def h(x):return hashlib.sha256(str(x).encode()).hexdigest()

def case_key(c):return f"{c['id']}/{c['i']}"

def cfg(qid):return read(WS/'gkbench-p3-full-20261201/questions'/(qid+'.json'))

def receipt(qid):return read(MATCH/'receipts/wall/base'/qid/'0.json')

def restore(case):
    q=case['id'];rec=receipt(q);ref=Referee(cfg(q),rec['seed'])
    for x in rec['moves'][:case['i']]:ref.step(x['action'])
    return ref

def candidates(obs):
    # Both card roles are defined by exposed printed effects and disjoint economic priorities.
    plays=[(tuple(a),card_features(_spec(obs['hand'][a[1]]))) for a in obs['legal'] if a[0]=='play']
    pairs=[]
    for prep,p in plays:
        if p.setup<1:continue
        for cash,c in plays:
            if c.payoff<=p.payoff or p.setup<=c.setup or c.immediate<=p.immediate:continue
            pairs.append((p.setup-c.setup,c.immediate-p.immediate,c.payoff-p.payoff,prep,cash))
    if not pairs:return None
    return min(pairs,key=lambda o:(-o[0],-o[1],-o[2],o[3],o[4]))


def main():
    engine.setup();install()
    p=read(MATCH/'panel.json');cases=defaultdict(list);counts=Counter();by_family={}
    for q in p['questions']:
        qid=q['id'];rec=receipt(qid);ref=Referee(cfg(qid),rec['seed']);eligible=0
        for i,m in enumerate(rec['moves']):
            obs=ref.obs(); counts['screen']+=1
            if len(obs['legal'])>1:counts['nonforced']+=1
            pair=candidates(obs)
            if pair:
                dscore,immed,payoff,prep,cash=pair
                r=dict(id=qid,family=q['family'],specialty=q['specialty'],i=i,turn=obs['exam']['turn'],
                       prep=list(prep),cash=list(cash),prep_card=obs['hand'][prep[1]],cash_card=obs['hand'][cash[1]],
                       prep_setup_advantage=dscore,cash_printed_gain_advantage=immed,cash_printed_payoff_advantage=payoff)
                cases[q['specialty']].append(r);eligible+=1
            ref.step(m['action'])
        counts['eligible_screens']+=eligible;by_family[qid]=eligible
    selected=[min(v,key=lambda c:h('public-setup/family-screen/v1/'+case_key(c))) for s,v in sorted(cases.items())]
    doc=dict(protocol='Select one eligible public screen per specialty by hash, pooling the two matched held-out families per specialty, first archived practice deal each. Require a strictly superior printed setup resource effect and strictly smaller immediate and payoff effects than a visible alternative. Ground action ranks use these public features; no subsequent score enters selection. Evaluate all four forced controllers on eight fresh public-condition deals. Equal case weights; log(score) preparation × continuation interaction and marginal paired contrasts. One exploratory sample per specialty; no population-level guarantee.',true_deal_source='gkbench-first-conflict-20261202/match/receipts/wall/base, slot 0',selection_domain='public-setup/family-screen/v1',scoring_domain='forced-setup/independent-eval/v1',nworlds=8,counts=counts,eligible_by_family=by_family,cases=selected)
    out=HERE/'protocol.json';payload=json.dumps(doc,ensure_ascii=False,indent=2)+'\n'
    if out.exists():assert out.read_text()==payload
    else:out.write_text(payload)
    print(counts,[(c['specialty'],case_key(c)) for c in selected],flush=True)

if __name__=='__main__':main()
