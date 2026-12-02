"""Fit a card quality proxy using independent, paired, publicly executable action continuations."""
from collections import defaultdict, Counter
import hashlib,json,math
from pathlib import Path
import sys
import numpy as np
from card_value import scale_features,HERE

ROOT=HERE.parents[1]
SRC=ROOT/'gkbench-public-continuation-20261202/learn/rows'
PANEL=HERE.parent/'bench/panel.json'
sys.path.insert(0,str(ROOT/'gkbench-p4-20261201/reveal'))
from options import card_features
import os
from gkbench import engine

def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def printed(cid,u):
    card=card_features((cid,u,(),()))
    return [math.log1p(card.immediate)/3, card.payoff/5,card.setup/5,card.extra/4,
            float('-ido-' in cid),float('-acc-' in cid), min(u,3)/3]

def scale_fit(x,y,w):
    mu=np.average(x,axis=0,weights=w)
    sd=np.maximum(.1,np.sqrt(np.average((x-mu)**2,axis=0,weights=w)))
    z=(x-mu)/sd; intercept=np.average(y,weights=w)
    cf=np.linalg.solve((z.T*w)@z+3*np.eye(z.shape[1]),(z.T*w)@(y-intercept))
    return dict(mean=mu.tolist(),std=sd.tolist(),coef=cf.tolist(),intercept=float(intercept))

def main():
    engine.setup()
    families={q['family'] for q in read(PANEL)['questions']}
    docs=[read(p) for p in sorted(SRC.glob('*.json'))]
    docs=[d for d in docs if d['family'] not in families]
    ids=sorted({r['obs']['hand'][a[1]]['id'] for d in docs for r in d['rows'] for a in r['legal'] if a[0]=='play'})
    cardmap={cid:i+7 for i,cid in enumerate(ids)}; nx=7+len(ids)
    X=[];Y=[];F=[];W=[];xs=[];ys=[];ws=[];fs=[];paired=0;scored=0
    for d in docs:
        f=d['family']
        for r in d['rows']:
            scores=np.array(r['scores'],dtype=float);scored+=scores.size
            idx=int(np.argmax(r['logits']))
            xs.append(scale_features(r['obs']))
            baseline=float(np.mean(scores[:,idx]))
            ys.append(math.log1p(baseline));ws.append(1/len(d['rows']));fs.append(f)
            acts=[(i,a) for i,a in enumerate(r['legal']) if a[0]=='play']
            if len(acts)<2:continue
            y=np.array([scores[:,i].mean() for i,_ in acts])/max(1,baseline)
            x=np.zeros((len(acts),nx))
            for k,(_,a) in enumerate(acts):
                c=r['obs']['hand'][a[1]];cid=c['id'];x[k,:7]=printed(cid,c.get('u',0));x[k,cardmap[cid]]=1
            # Normalize the same-world contrasts in units of this public policy's terminal scale.
            # Give each archived screen equal total weight within its family.
            X.extend(x-x.mean(axis=0));Y.extend(y-y.mean());F.extend([f]*len(acts));W.extend([1/(len(d['rows'])*len(acts))]*len(acts));paired+=len(acts)*scores.shape[0]
    X=np.array(X);Y=np.array(Y);W=np.array(W);F=np.array(F)
    xs,ys,ws,fs=map(np.array,(xs,ys,ws,fs))
    reg=np.r_[np.full(7,.35),np.full(len(ids),1.)]
    def fit(mask):
        x=X[mask];y=Y[mask];w=W[mask]
        return np.linalg.solve((x.T*w)@x+np.diag(reg),(x.T*w)@y)
    coef=fit(np.ones(len(Y),bool)); sm=scale_fit(xs,ys,ws)
    table=Path(os.environ['GKMS_ROOT'])/'GakumasCLI/ro/master/tables/ProduceCard.jsonl'
    cards={}
    for l in table.open():
        row=json.loads(l).get('decoded')
        if not row:continue
        cid=row['id'];u=int(row.get('upgradeCount',0))
        pred=float(np.dot(coef[:7],printed(cid,u))+ (coef[cardmap[cid]] if cid in cardmap else 0.))
        cards.setdefault(cid,{})[u]=max(-.25,min(.25,pred))
    cv=[];fit_scales=[]
    for f in sorted(set(F)):
        tt=F==f;pred=X[tt]@fit(~tt)
        cv.extend(zip(Y[tt].tolist(),pred.tolist(),W[tt].tolist()))
        ss=fs==f;s=scale_fit(xs[~ss],ys[~ss],ws[~ss]);pred=np.array(s['intercept'])+((xs[ss]-s['mean'])/s['std'])@s['coef']
        fit_scales.extend(abs(pred-ys[ss]).tolist())
    y,p,w=np.array(cv).T
    out=dict(weights=cards,scale=sm,schema=1)
    (HERE/'model.json').write_text(json.dumps(out,sort_keys=True,separators=(',',':'))+'\n')
    capture=dict(archived_docs=len(docs),train_families=sorted({d['family'] for d in docs}),excluded_families=sorted(families),source_qids=sorted(d['question'] for d in docs),screens=len(xs),all_action_world_terminal_scores=scored,
                 paired_card_action_world_scores=paired,printed_features=['log1p(immediate)/3','payoff/5','setup/5','extra/4','idol unique','accident','upgrade capped at 3 / 3'],
                 coef_printed=coef[:7].tolist(),regularizer=[.35,1.],value_primitive='within-screen public next-play advantage proxy; availability effect of a card is not directly identified',
                 calibration='raw point scale predicts log1p forced public UINet-first terminal return; unpenalized prior not used at run time',
                 cv_zero_rmse=float(np.sqrt(np.average(y**2,weights=w))),cv_fitted_rmse=float(np.sqrt(np.average((p-y)**2,weights=w))),
                 cv_mean_abs_scale_log_err=float(np.mean(fit_scales)),coverage=len(cards),tiers=sum(len(v) for v in cards.values()),
                 model_sha=sha(HERE/'model.json'),panel_sha=sha(PANEL),inputs={d['question']:sha(SRC/(d['question']+'.json')) for d in docs})
    (HERE/'training.json').write_text(json.dumps(capture,indent=2)+'\n')
    print({k:capture[k] for k in ['archived_docs','screens','paired_card_action_world_scores','coverage','tiers','cv_zero_rmse','cv_fitted_rmse','cv_mean_abs_scale_log_err','model_sha']})
if __name__=='__main__':main()
