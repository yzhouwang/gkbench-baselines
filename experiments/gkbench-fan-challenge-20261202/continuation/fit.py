"""Family cross-fitted action changes, then one check on held-out development families."""
from collections import defaultdict
import json
import math
from pathlib import Path
import statistics
import numpy as np
HERE=Path(__file__).resolve().parent
WORK=HERE.parents[1]
MARGIN=0.015
def data(which):
    panel='bench' if which=='primary' else 'confirm'
    qs=json.loads((WORK/f'gkbench-six-20261201/{panel}/panel.json').read_bytes())['questions']
    ds=[]
    for q in qs:
        for slot in (0,1):
            p=HERE/'rows'/which/q['id']/f'{slot}.json'
            rows=json.loads(p.read_bytes())
            ds.extend(dict(**r,family=q['family'],screen=f"{q['id']}/{slot}/{r['index']}") for r in rows)
    return ds

def train(ds):
    x=np.array([r['features'] for r in ds]);y=np.array([r['delta'] for r in ds])
    scale=np.maximum(.025,np.sqrt(np.mean(x*x,axis=0)))
    z=x/scale
    coef=np.linalg.solve(z.T@z+np.eye(z.shape[1])*10,z.T@np.clip(y,-.6,.6))
    return coef/scale
def compare(rows,coef):
    by=defaultdict(list)
    for r in rows:by[r['screen']].append(r)
    out=[]
    for screen,opts in by.items():
        forecasts=[float(coef@r['features']) for r in opts]
        j=int(np.argmax(forecasts)); choice=forecasts[j]>MARGIN
        out.append(dict(screen=screen,family=opts[j]['family'],gain=opts[j]['delta'] if choice else 0,changed=choice,forecast=forecasts[j]))
    return out
def summary(rows):
    return dict(screens=len(rows),families=len({r['family'] for r in rows}),changes=sum(r['changed'] for r in rows),win=sum(r['gain']>0 for r in rows),loss=sum(r['gain']<0 for r in rows),geometric_gain_percent=100*math.expm1(statistics.mean(r['gain'] for r in rows)))
def main():
    training=data('primary');hold=data('confirm');oof=[]
    for f in sorted({r['family'] for r in training}):
        oof.extend(compare([r for r in training if r['family']==f],train([r for r in training if r['family']!=f])))
    coef=train(training);test=compare(hold,coef)
    doc=dict(training=summary(oof),development=summary(test),fit=dict(coef=coef.tolist(),margin=MARGIN),training_rows=oof,development_rows=test)
    (HERE/'fit.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(doc['training'],doc['development'])
if __name__=='__main__':main()
