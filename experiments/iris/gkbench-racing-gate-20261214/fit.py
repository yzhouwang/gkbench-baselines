"""Family-blocked checks on historical prefixes. No held-out scores are loaded."""
from prepare import *
from features import inputs,predict
import numpy as np,math
from statistics import fmean
def examples():
    fresh={u['seed'] for u in read(D/'panel.json')}
    first=read(OLD/'panel.json')
    archive=W/'gkbench-racing-32-confirm-20261214'
    other=read(archive/'panel.json')
    hashes=read(OLD/'smoke.json')['hashes']
    origins=set();pairs={};unpriced=0
    for row in (D/'labels.jsonl').read_text().splitlines():
        r=json.loads(row)
        s=(first if r['source']=='sl' else other)[r['index']]
        assert all(r[k]==val for k,val in s.items())
        assert r['seed'] not in fresh and r['seed'] not in origins and hashes[str(r['code'])]==r['model_hash']
        origins.add(r['seed'])
        unpriced+=r['unpriced']
        for e in r['examples']:
            p=e['proposal']
            assert 0<p<e['first_width'] and e['original_move']==e['root_moves'][p]
            assert e['first_hash']==hashlib.sha256(str(e['scores8']).encode()).hexdigest()[:24]
            a,b=e['validation']
            assert len(a)==len(b)==16
            y=math.fsum(math.log(max(100,w))-math.log(max(100,v)) for v,w in zip(a,b))/16
            assert abs(y-e['validation_log_gain'])<1e-11
            key=(e['race_screen'],tuple(e['root_moves'][0]),tuple(e['root_moves'][p]))
            if key in pairs:continue
            pairs[key]=(r['family'],r['plan'],inputs(e,r['code']),y)
    return list(pairs.values()),len(origins),unpriced
def fit(x,y,penalty):
    mu=x.mean(0)
    sd=np.maximum(x.std(0),.05)
    z=np.clip((x-mu)/sd,-4,4)
    z0=z.mean(0)
    z=z-z0
    # Bound the influence of a few unusually large terminal ratios when learning the slope.
    v=np.clip(y,-.25,.25)
    beta=np.linalg.solve(z.T@z+np.eye(x.shape[1])*(penalty*len(x)),z.T@(v-v.mean()))
    return mu,sd,beta,float(v.mean()-z0@beta)
def summary(y,pred):
    take=pred>0
    return dict(n=len(y),actual_positive=int(sum(y>1.e-12)),keep=int(take.sum()),
        all=float(y.mean()),gated=float((y*take).mean()),veto_delta=float((-y*(~take)).mean()),
        mse=float(((pred-y)**2).mean()),corr=float(np.corrcoef(pred,y)[0,1]))
def main():
    data,n,skip=examples()
    print('Training:',n,'games',len(data),'unique pairs',skip,'unpriced')
    assert n==960 and not list((D/'out').glob('*.json'))
    fam,plan,x,y=zip(*data)
    y=np.array(y);plan=np.array(plan);fam=np.array(fam)
    levels=sorted(set(fam));names=sorted(x[0])
    X=np.array([[a[k] for k in names] for a in x],float)
    # Pre-set conservative regularization. Hold entire families out of each prediction.
    penalty=.15
    val=np.empty(len(data))
    for u in levels:
        mask=fam==u
        mu,sd,b,offset=fit(X[~mask],y[~mask],penalty)
        val[mask]=offset+np.clip((X[mask]-mu)/sd,-4,4)@b
    reports={}
    for group in ('Sense','Logic','Anomaly','all'):
        test=plan==group if group!='all' else np.ones(len(data),bool)
        reports[group]=summary(y[test],val[test])
        print(group,reports[group])
    mu,sd,b,offset=fit(X,y,penalty)
    model=dict(coef=dict(zip(names,b)),mean=dict(zip(names,mu)),sd=dict(zip(names,sd)),intercept=offset,penalty=penalty,
        train_n=n,unique=len(y),families=len(levels))
    for features,value in zip(x,offset+np.clip((X-mu)/sd,-4,4)@b):
        assert abs(predict(model,features)-value)<1e-10
    save(D/'model.json',model)
    save(D/'training.json',dict(family_cv=reports,origins=n,families=len(levels),unique=len(y),unpriced=skip))
    print('Frozen',digest(D/'model.json'))
if __name__=='__main__':main()
