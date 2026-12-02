"""Paired public leaf estimates after one move and two public follow-ups."""
import json
import math
from pathlib import Path
import sys
import time

import numpy as np

HERE=Path(__file__).resolve().parent
WORK=HERE.parents[1]
sys.path[:0]=[str(WORK/'gkbench-baselines-release/algorithms'),str(WORK/'gkbench-public-continuation-20261202/planner'),str(WORK/'gkbench-p4-20261201/reveal/neural'),str(WORK/'gkbench-p4-20261201/reveal')]
from ghl_fan_budget import FanBudget
from ghl_p3 import canonical_world,decision_seed
from conditional import battle_view,view,world_stream
from net import padded_feeds
from gkbench.algos.base import Decision
from gkms_uinet.encode import VALUE_SHIFT

def public_heads(net,obs,cache,deadline):
    keys=[json.dumps(o,sort_keys=True,separators=(',',':')) for o in obs]
    unseen={k:o for k,o in zip(keys,obs) if k not in cache}
    items=list(unseen.items())
    for start in range(0,len(items),8):
        if deadline is not None and time.monotonic()>deadline: raise TimeoutError
        batch=items[start:start+8]
        rows=[net.policy.encode(o,net.policy.f) for _,o in batch]
        feeds=padded_feeds([{k:r[k] for k in net.policy.inputs} for r in rows])
        logits,values=net.policy.sess.run(['logit','value'],feeds,net.run_options)
        for i,(key,o) in enumerate(batch):
            j=int(np.argmax(logits[i,:len(o['legal'])]))
            cache[key]=(tuple(o['legal'][j]),float(values[i,2])+VALUE_SHIFT)
    return [cache[k] for k in keys]

def features(net,obs,canonical,meta,baseline,deadline=None):
    scores={tuple(a):v for a,v in meta['root_values']}
    acts=list(scores)
    if baseline not in scores or len(scores)<2:return {}
    worlds=list(world_stream(canonical,obs,"public-successor-r67-v1",4))
    probs=dict(zip(map(tuple,obs['legal']),net.probabilities(obs)))
    lanes=[]
    for a in acts:
        for w in worlds:
            b=battle_view(w.clone(),obs)
            b.step(a)
            lanes.append(b)
    beyond={}
    cache={}
    for depth in range(1,4):
        live=[i for i,b in enumerate(lanes) if not b.finished]
        heads=dict(zip(live,public_heads(net,[view(lanes[i]) for i in live],cache,deadline)))
        if depth in (1,3):
            v=[heads[i][1] if i in heads else math.log1p(b.score) for i,b in enumerate(lanes)]
            beyond[depth]=dict(zip(acts,np.array(v).reshape(len(acts),len(worlds))))
        if depth<3:
            for i,(a,_) in heads.items():
                lanes[i].step(a)
    phase=(obs['exam']['turn']-1)/max(1,obs['exam']['limit']-1)
    raw={}
    for a in acts:
        if a==baseline:continue
        d1=beyond[1][a]-beyond[1][baseline]
        d3=beyond[3][a]-beyond[3][baseline]
        gap=math.log1p(scores[a])-math.log1p(scores[baseline])
        lprob=math.log(max(probs[a],1e-10))-math.log(max(probs[baseline],1e-10))
        core=np.array([gap,np.clip(lprob,-12,12)/8,np.mean(d1),np.mean(d3)])
        raw[a]=np.r_[core,core*phase,core*int(a[0]!=baseline[0]),np.std(d3),float(a[0]=='end'),float(a[0]=='drink'),1.].tolist()
    return raw
class Challenger(FanBudget):
    def __init__(self,threads=2):
        super().__init__(threads)
        self.fit=json.loads((HERE/'fit.json').read_text())['fit']
    def decide(self,ctx):
        decision=super().decide(ctx)
        if decision.meta.get('completed_roots',0)<2 or decision.meta.get('cutoff'):return decision
        stop=getattr(ctx,'deadline',None)
        if stop:stop-=.18
        base=tuple(decision.action)
        canonical=canonical_world(ctx.worlds(1)[0],decision_seed(ctx.obs))
        try: rows=features(self.net,ctx.obs,canonical,decision.meta,base,stop)
        except TimeoutError:return decision
        if rows:
            d={a:np.dot(x,self.fit['coef']) for a,x in rows.items()}
            win=max(d,key=d.get)
            if d[win]>self.fit['margin']:
                decision.meta.update(successor_change=1,fan_action=base,predicted_log_gain=float(d[win]))
                if getattr(ctx,'record_incumbent',None):ctx.record_incumbent(win)
                return Decision(win,decision.meta)
        return decision
