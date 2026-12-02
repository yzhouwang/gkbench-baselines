"""Certify the exact greedy action while evaluating only UINet's policy output."""
import hashlib
import json
import math
import sys
import time

import numpy as np

import public_policy as base
from speed import FastReadout


class CertifiedChoice(FastReadout):
    def choose(self,obs):
        legal=list(map(tuple,obs['legal']))
        if len(legal)==1:
            return legal[0],True
        net=self.model.prior.policy
        x=net.encode(obs,net.f)
        feed={k:x[k] for k in net.inputs}
        logits,=net.sess.run(['logit'],feed,self.model.prior.run_options)
        logits=logits[0,:len(legal)].astype(float)
        lower_center=self.scores(obs,logits,np.zeros_like(logits))
        rank=np.argsort(-lower_center,kind='stable')
        gap=lower_center[rank[0]]-lower_center[rank[1]]
        phase=base.phase(obs); level=sum(math.log1p(max(0,v)) for _,v,_ in obs.get('status',[]))/15
        w=self.coeff[0,8]+phase*self.coeff[1,8]+(1-phase)*level*self.coeff[2,8]
        plan=obs['exam'].get('plan',0)
        if plan in (1,2,3):
            w+=self.coeff[plan+2,8]
        # The common score centering cancels. The clipped difference of any two
        # centered advantages lies in [-6,+6]. Leave room for roundoff at the boundary.
        if gap>6*abs(w)+1e-8:
            return legal[rank[0]],True
        adv,=net.sess.run(['adv'],feed,self.model.prior.run_options)
        raw=base.action_features(obs,legal,logits,adv[0,:len(legal)].astype(float))
        scores=raw@self.model.model['action_coef']+self.strength*(logits-logits.max())
        return legal[int(np.argmax(scores))],False


def main():
    from gkbench import engine
    engine.setup()
    sys.path.insert(0,str(base.WORK/'gkbench-six-20261201/fairjudge'))
    import fairjudge
    from pathlib import Path
    p=base.PublicPolicy('new',threads=1);fast=CertifiedChoice(p)
    rows=[]
    for f in sorted((base.HERE/'rows').glob('*.json')):
        d=json.loads(f.read_bytes());rows.extend((d['family'],r['obs']) for r in d['rows'])
    for r in json.loads((base.HERE.parent/'gaps/panel.json').read_bytes())['states']:
        obs=fairjudge.rebuild(json.loads((base.WORK/r['receipt']).read_bytes()),r['index']).obs();rows.append((r['family'],obs))
    flags=[]; drifts=[];expected=[]
    for f,obs in rows:
        act=p.act(obs)
        a,b=fast.choose(obs)
        assert act==a
        flags.append(b);expected.append(a)
        nn=p.prior.policy
        x=nn.encode(obs,nn.f);feed={k:x[k] for k in nn.inputs}
        joint=nn.sess.run(['logit','adv','value'],feed,p.prior.run_options)
        apart=[nn.sess.run([name],feed,p.prior.run_options)[0] for name in ['logit','adv']]
        drifts.append(max(abs(j-s).max().item() for j,s in zip(joint,apart)))
    families=sorted({f for f,o in rows});ix={v:k for k,v in enumerate(families)}
    times=np.zeros((len(families),2,2)); rng=np.random.default_rng(448)
    for repeat in range(4):
        for j in rng.permutation(len(rows)):
            fam,o=rows[j]
            order=(0,1) if (j+repeat)%2==0 else (1,0)
            for i in order:
                start=time.perf_counter_ns();cpu=time.thread_time_ns()
                a=p.act(o) if i==0 else fast.choose(o)[0]
                times[ix[fam],i,:]+=[(time.perf_counter_ns()-start)/1e6,(time.thread_time_ns()-cpu)/1e6]
                assert a==expected[j]
    t=times.sum(axis=0);n=len(rows)*4
    boot=times[rng.integers(len(families),size=(10000,len(families)))].sum(axis=1)
    ci=np.quantile(boot[:,0]/boot[:,1],(.025,.975),axis=0)
    out=dict(screens=len(rows),ranking_required=False,actions_equal=len(rows),certified=sum(flags),fallback=len(rows)-sum(flags),
             certified_heldout=sum(flags[129:]),fams=len(families),split_head_output_max_drift=max(drifts),
             repetitions=4,base_ms=(t[0]/n).tolist(),new_ms=(t[1]/n).tolist(),speedup=(t[0]/t[1]).tolist(),
             lower95=ci[0].tolist(),upper95=ci[1].tolist(),weights=hashlib.sha256(base.WEIGHTS.read_bytes()).hexdigest(),
             source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    (base.HERE/'certify.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
if __name__=='__main__':main()
