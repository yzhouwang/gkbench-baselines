"""Fit paired advantage and terminal-value heads, select prior regularization on separate families."""
from collections import Counter,defaultdict
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import public_policy as model

HERE=model.HERE
def sha(s):return hashlib.sha256(s.encode()).hexdigest()

def augment(doc):
    rows=[]
    for row in doc['rows']:
        o=row['obs'];actions=list(map(tuple,row['legal']))
        scores=np.log1p(np.asarray(row['scores']))
        logits=np.asarray(row['logits']);adv=np.asarray(row['adv'])
        features=model.action_features(o,actions,logits,adv)
        base=int(np.argmax(logits)); median=row['median']
        rows.append(dict(family=doc['family'],qid=doc['question'],specialty=doc['specialty'],source=row['label'],
                         x=features,y=scores.mean(axis=0)-scores.mean(),scores=scores,base=base,logits=logits,
                         v=model.value_features(o,median),vt=scores[:,base].mean()-median,
                         setup_switch=row.get('old_would_setup') is False))
    return rows

def fit(rows):
    # Give each public state equal total weight, independent of its branching factor.
    X=np.concatenate([r['x']/np.sqrt(len(r['x'])) for r in rows])
    Y=np.concatenate([r['y']/np.sqrt(len(r['x'])) for r in rows])
    Xv=np.stack([r['v'] for r in rows]);Yv=np.array([r['vt'] for r in rows])
    A=np.linalg.solve(X.T@X+3*np.eye(X.shape[1]),X.T@Y)
    V=np.linalg.solve(Xv.T@Xv+1*np.eye(Xv.shape[1]),Xv.T@Yv)
    return A,V

def gain(rows,coef,prior):
    changes=[]
    per=defaultdict(list)
    for r in rows:
        selected=int(np.argmax(r['x']@coef+prior*r['logits']))
        changes.append(int(selected!=r['base']))
        per[r['family']].append(float(np.mean(r['scores'][:,selected]-r['scores'][:,r['base']])))
    return float(np.mean([np.mean(v) for v in per.values()])),sum(changes)

def main():
    start=time.perf_counter();cpu=time.process_time()
    from gkbench import engine
    engine.setup()
    files=sorted((HERE/'rows').glob('*.json'));docs=[json.loads(p.read_bytes()) for p in files]
    assert len(docs)==24 and all(len(x['rows'])>=3 for x in docs)
    by=defaultdict(list)
    for d in docs:by[d['specialty']].append(d['family'])
    assert len(by)==6 and all(len(v)==4 for v in by.values())
    # Four family-held-out folds, each representing every specialty exactly once.
    folds={f:j for s,fs in by.items() for j,f in enumerate(sorted(fs,key=lambda i:sha('public-fold-v1/'+i)))}
    rows=[r for d in docs for r in augment(d)]
    priors=[.01,.03,.06,.12]
    evidence={p:[] for p in priors}
    changed={p:0 for p in priors}
    value_err=[]; net_err=[]
    for fold in range(4):
        train=[r for r in rows if folds[r['family']]!=fold]
        test=[r for r in rows if folds[r['family']]==fold]
        A,V=fit(train)
        for p in priors:
            g,n= gain(test,A,p)
            evidence[p].append(g);changed[p]+=n
        for r in test:
            value_err.append(abs(float(r['v']@V-r['vt'])));net_err.append(abs(float(r['vt'])))
    # Predeclared tie break prefers the stronger imitation prior.
    best=max(priors,key=lambda p:(np.mean(evidence[p]),p))
    A,V=fit(rows)
    sums=Counter(); stats=Counter()
    for d in docs:
        stats.update(d['stats'])
        for row in d['rows']:
            n=len(row['legal']);sums['screens']+=1;sums['world_action_outcomes']+=4*n;sums['worlds']+=4
            if row['label'].endswith('after-setup'):
                sums['post_setup']+=1
                sums['post_setup_old_would_not_play']+=not row['old_would_setup']
            sums['nonpositive']+=int(np.sum(np.asarray(row['scores'])<=0))
    stamp={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [HERE/'plan.json',HERE/'fit.py',HERE/'public_policy.py',HERE/'generate.py']}
    weights=dict(schema=1,action_coef=A.tolist(),value_coef=V.tolist(),prior_strength=best,folds=folds,
                 source_hashes=stamp,log_targets='log1p(terminal score); frozen UINet greedy continuation; paired world-centered advantages',
                 data_hash=sha(''.join(hashlib.sha256(p.read_bytes()).hexdigest() for p in files)))
    weights_path=HERE/'weights.json'
    blob=json.dumps(weights,sort_keys=True,indent=2)+'\n'
    if weights_path.exists():assert weights_path.read_text()==blob
    else:
        temp=weights_path.with_suffix('.tmp');temp.write_text(blob);temp.replace(weights_path)
    report=dict(sums=sums,stats=stats,train_families=24,dev_policy_oof_logdiff={k:float(np.mean(v)) for k,v in evidence.items()},
                oof_changed=changed,coefficient=best,net_value_mae=float(np.mean(net_err)),adapted_value_mae=float(np.mean(value_err)),
                total_rollout_cpu=sum(d['cpu'] for d in docs),total_worker_wall=sum(d['wall'] for d in docs),
                fitting_cpu=time.process_time()-cpu,fitting_wall=time.perf_counter()-start,
                weights_sha=hashlib.sha256(blob.encode()).hexdigest())
    (HERE/'training.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report),flush=True)
if __name__=='__main__':main()
