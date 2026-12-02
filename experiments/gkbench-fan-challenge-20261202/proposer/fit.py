"""Family-held-out study of nomination and observed public-return lift on supported historical pairs."""
import json
from collections import defaultdict
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
def unpack(r):
    r['x']=np.array(r['x'])
    for k in ['public','y']:
        r[k] = np.array(r[k], dtype=float)
    return r

def moments(rows):
    matrices, targets = [], []
    for r in rows:
        X=r['x']
        for name,weight in [('y',1.),('public',12.)]:
            y=r[name]
            ok=np.isfinite(y)
            if sum(ok)<2:
                continue
            xx=X[ok]-np.mean(X[ok],axis=0)
            yy=y[ok]-np.mean(y[ok])
            w=np.sqrt(weight/sum(ok))
            matrices.append(xx*w)
            targets.append(np.clip(yy,-1.,1.)*w)
    A=np.vstack(matrices)
    b=np.hstack(targets)
    return A.T@A,A.T@b

def outside(r,w,gate):
    menu = r['menu']
    pred = r['x'] @ w
    candidates = [i for i,a in enumerate(r['legal']) if i not in menu and a[0]!='end']
    if not candidates: return None
    out=max(candidates,key=lambda i:pred[i])
    return out if pred[out] > max(pred[menu]) + gate else None

def main():
    rows=[unpack(r) for r in json.loads((HERE/'examples.json').read_bytes())]
    by=defaultdict(list)
    for r in rows: by[r['family']].append(r)
    mom={k:moments(v) for k,v in by.items()}
    a=sum(t[0] for t in mom.values())+2.*np.eye(len(next(iter(mom.values()))[1]))
    b=sum(t[1] for t in mom.values())
    weight=np.linalg.solve(a,b)
    # Prespecified >=1% predicted gap, followed by a 2% FanBudget search advantage.
    gate=.01
    checks=[]
    for f,vs in by.items():
        cv=np.linalg.solve(a-mom[f][0],b-mom[f][1])
        nominated=0; delta=[]; pub=[]; public_coverage=0; proposed=[]
        for r in vs:
            idx=outside(r,cv,gate)
            if idx is None: continue
            nominated+=1
            gain=r['y'][idx]-max(r['y'][r['menu']])
            delta.append(gain)
            proposed.append(r['legal'][idx][0])
            known=r['public']; menu=[i for i in r['menu'] if np.isfinite(known[i])]
            if np.isfinite(known[idx]) and menu:
                public_coverage+=1
                pub.append(known[idx]-max(known[menu]))
        checks.append(dict(family=f,states=len(vs),proposals=nominated,oracle_gaps=delta,public_gaps=pub,
                           proposed=proposed,covered_public=public_coverage))
    (HERE/'weights.json').write_text(json.dumps(dict(coef=weight.tolist(),proposal_gate=gate,accept_margin=.02)))
    (HERE/'training-cv.json').write_text(json.dumps(checks))
    for k in ['oracle_gaps','public_gaps']:
        v=[n for r in checks for n in r[k]]
        print(k,len(v),float(np.mean(v)) if v else None)
    print('states',len(rows),'families',len(by),'proposals',sum(r['proposals'] for r in checks))
if __name__ == '__main__': main()
