"""Factor an action-affine readout before computing per-action scores; retain full old path for close ties."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
import math
import time

import numpy as np

import public_policy as base

class FastReadout:
    def __init__(self, model):
        self.model=model
        self.coeff=model.load()['action_coef'].reshape(6,9)
        self.strength=model.model['prior_strength']

    def heads(self,obs):
        net=self.model.prior.policy
        x=net.encode(obs,net.f)
        n=len(obs['legal'])
        logits,adv=net.sess.run(['logit','adv'],{k:x[k] for k in net.inputs},self.model.prior.run_options)
        return logits[0,:n].astype(float),adv[0,:n].astype(float)

    def scores(self,obs,logits,adv):
        legal=obs['legal']
        t=base.phase(obs)
        level=sum(math.log1p(max(0,v)) for _,v,_ in obs.get('status',[]))/15
        weights=self.coeff[0]+t*self.coeff[1]+(1-t)*level*self.coeff[2]
        plan=obs['exam'].get('plan',0)
        if plan in (1,2,3):
            weights=weights+self.coeff[plan+2]
        raw=(weights[7]/3)*np.clip(logits-logits.max(),-12,0)+weights[8]*np.clip(adv-adv.mean(),-3,3)
        for i,action in enumerate(legal):
            if action[0]=='play':
                card=base.card_features(base._spec(obs['hand'][action[1]]))
                raw[i]+=weights[0]+weights[3]*math.log1p(card.immediate)/3+weights[4]*card.payoff/5+weights[5]*card.setup/5+weights[6]*card.extra/4
            elif action[0]=='drink':
                raw[i]+=weights[1]
            elif action[0]=='end':
                raw[i]+=weights[2]
        return raw-raw.mean()+self.strength*(logits-logits.max())

    def rank(self,obs):
        legal=list(map(tuple,obs['legal']))
        if len(legal)<2:return legal
        logits,adv=self.heads(obs)
        scores=self.scores(obs,logits,adv)
        # The transformation is algebraically equivalent; use the original floating-point expression
        # for nearly tied candidates where equivalent rearrangements could change ordering.
        if np.min(np.diff(np.sort(scores)))<1e-9:
            scores=base.action_features(obs,legal,logits,adv)@self.model.model['action_coef']+self.strength*(logits-logits.max())
        return [legal[i] for i in sorted(range(len(legal)),key=lambda i:-scores[i])]


def new_scores(obs,policy,logits,adv):
    legal=list(map(tuple,obs['legal']))
    return base.action_features(obs,legal,logits,adv)@policy.model['action_coef']+policy.model['prior_strength']*(logits-logits.max())

def main():
    from gkbench import engine
    engine.setup()
    from pathlib import Path
    import sys
    sys.path.insert(0,str(base.WORK/'gkbench-six-20261201/fairjudge'))
    import fairjudge
    p=base.PublicPolicy('new',threads=1);fast=FastReadout(p)
    rows=[]
    for f in sorted((base.HERE/'rows').glob('*.json')):
        doc=json.loads(f.read_bytes())
        for r in doc['rows']:rows.append((doc['family'],r['obs']))
    training_count=len(rows)
    gap=base.HERE.parent/'gaps/panel.json'
    for r in json.loads(gap.read_bytes())['states']:
        receipt=json.loads((base.WORK/r['receipt']).read_bytes())
        rows.append((r['family'],fairjudge.rebuild(receipt,r['index']).obs()))
    err=[];drift=[];margins=[];parity=0
    for f,obs in rows:
        logits,adv,_=p.heads(obs); log2,ad2=fast.heads(obs)
        drift.append(max(float(abs(logits-log2).max()),float(abs(adv-ad2).max())))
        exact=new_scores(obs,p,logits,adv); proposed=fast.scores(obs,log2,ad2)
        err.append(float(abs(exact-proposed).max()))
        margins.append(float(np.min(np.diff(np.sort(proposed)))))
        parity+=fast.rank(obs)==p.rank(obs)
    assert parity==len(rows) and max(err)<1e-6
    families=sorted({f for f,o in rows});ix={v:k for k,v in enumerate(families)}
    times=np.zeros((len(families),2,2))
    rng=np.random.default_rng(231202)
    # Alternate order for each individual screen, then reverse it on the next repetition.
    for repeat in range(4):
        for j in rng.permutation(len(rows)):
            fam,o=rows[j]
            order=(0,1) if (j+repeat)%2==0 else (1,0)
            for i in order:
                s=time.perf_counter_ns();c=time.thread_time_ns()
                rank=(p if i==0 else fast).rank(o)
                times[ix[fam],i,0]+=(time.perf_counter_ns()-s)/1e6
                times[ix[fam],i,1]+=(time.thread_time_ns()-c)/1e6
    total=times.sum(axis=0)
    draws=rng.integers(len(families),size=(10000,len(families)))
    boot=times[draws].sum(axis=1)
    speed=total[0]/total[1]
    ci=np.quantile(boot[:,0]/boot[:,1],(.025,.975),axis=0)
    out=dict(screens=len(rows),train_screens=training_count,heldout_screens=len(rows)-training_count,families=len(families),
             all_rank_match=parity,max_abs_score_error=max(err),max_abs_onnx_output_drift=max(drift),
             close_tie_fallback_screens=sum(x<1e-9 for x in margins),timing_repeats=4,original_mean_ms=(total[0]/(len(rows)*4)).tolist(),
             optimized_mean_ms=(total[1]/(len(rows)*4)).tolist(),speedup_wall_cpu=speed.tolist(),
             family_bootstrap95_low=ci[0].tolist(),family_bootstrap95_high=ci[1].tolist(),
             model_sha=sha256(base.WEIGHTS.read_bytes()).hexdigest(),source=sha256(Path(__file__).read_bytes()).hexdigest())
    (base.HERE/'speed.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
if __name__=='__main__':main()
