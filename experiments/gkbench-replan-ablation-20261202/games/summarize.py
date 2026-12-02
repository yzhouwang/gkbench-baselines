"""Stratified family-then-deal bootstrap with paired assignment, plus independent playing costs."""
import csv
import json
import math
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
ARMS=('F','B','C')

def read(p):return json.loads(p.read_bytes())
def within(m,k):return [x['metrics'] for x in m if x['metrics'].get(k)]

def main():
    panel=read(HERE/'panel.json')['questions']
    verified={(x['arm'],x['id'],x['deal']):x for x in read(HERE/'stock-replay.json')['replay']}
    scores=np.zeros((5,2,2,3),dtype=float)
    output=[];times={k:[] for k in ARMS};flat=[]
    for qi,q in enumerate(panel):
        for deal in range(2):
            row=dict(collection=q['collection'],family=q['family'],question=q['id'],deal=deal,seed=q['seeds'][deal])
            games={}
            for j,arm in enumerate(ARMS):
                d=read(HERE/'receipts/wall'/arm/q['id']/f'{deal}.json')
                assert d['score']==verified[arm,q['id'],deal]['score']
                games[arm]=d;ms=d['moves'];s=within(ms,'natural_setup');b=within(ms,'intervention')
                hard=sum(bool(x['metrics'].get('hard_timeout')) for x in ms)
                assert len(s)<=1 and len(b)<=1 or hard
                hot=[x for x in ms if x['metrics'].get('legal_count',0)>1]
                seconds=[x['seconds'] for x in hot]
                times[arm].extend(seconds)
                cpu=sum(x['metrics'].get('policy_cpu_seconds',0) for x in ms)
                inter=next((i for i,x in enumerate(ms) if x['metrics'].get('intervention')),None)
                row.update({arm+'_score':d['score'],arm+'_cpu':cpu,arm+'_wall':sum(x['seconds'] for x in ms),
                            arm+'_setup':len(s),arm+'_intervention':inter,arm+'_overrun':hard})
                stats=dict(arm=arm,id=q['id'],slot=deal,score=d['score'],cpu=cpu,wall=row[arm+'_wall'],
                           moves=len(ms),free=len(hot),soft=sum(bool(x['metrics'].get('cutoff')) for x in ms),
                           overrun=hard,setups=len(s),interventions=len(b),complete=sum(z['replan'].get('full_comparison',0) for z in b),
                           changed_menu=sum(z['replan']['menu_changed'] for z in b),prep_seconds=sum(z.get('prep',{}).get('cpu',0) for z in s))
                flat.append(stats)
                scores[qi//2,qi%2,deal,j]=d['score']
            for a,b in [('B','C'),('B','F'),('C','F')]:
                aa=[x['action'] for x in games[a]['moves']];bb=[x['action'] for x in games[b]['moves']]
                first=next((i for i,p in enumerate(zip(aa,bb)) if p[0]!=p[1]),None)
                assert first is not None or aa==bb
                row[a+b+'_first_difference']=first
            output.append(row)
    assert len(output)==20
    with (HERE/'scores.csv').open('w',newline='') as f:
        csvwriter=csv.DictWriter(f,fieldnames=list(output[0]))
        csvwriter.writeheader();csvwriter.writerows(output)
    rng=np.random.default_rng(325031)
    n=20000
    cf=np.arange(5)[None,:,None,None]
    families=rng.integers(0,2,size=(n,5,2,1))
    seeds=rng.integers(0,2,size=(n,5,2,2))
    contrasts={}
    for left,right in [('B','F'),('C','F'),('B','C')]:
        a=scores[:,:,:,ARMS.index(left)];b=scores[:,:,:,ARMS.index(right)]
        valid=(a>0)&(b>0)
        diff=np.where(valid,np.log(np.where(valid,a,1))-np.log(np.where(valid,b,1)),np.nan)
        point=np.nanmean(np.nanmean(diff,axis=2));boots=np.nanmean(np.nanmean(diff[cf,families,seeds],axis=3),axis=(1,2))
        lo,hi=np.nanquantile(np.expm1(boots),[.025,.975])
        contrasts[left+'/'+right]=dict(relative=math.expm1(point),low=lo,high=hi,win=int((a>b).sum()),tie=int((a==b).sum()),loss=int((a<b).sum()),nonpositive_pairs=int((~valid).sum()),raw_mean_difference=float(np.mean(a-b)))
    costs={}
    for arm in ARMS:
        subset=[x for x in flat if x['arm']==arm]
        keys=['cpu','wall','moves','free','soft','overrun','setups','interventions','complete','changed_menu','prep_seconds']
        costs[arm]={k:sum(x[k] for x in subset) for k in keys}
        costs[arm].update(decision_seconds_p50=float(np.median(times[arm])),decision_seconds_p95=float(np.quantile(times[arm],.95)),decision_seconds_max=max(times[arm]))
    doc=dict(contrasts=contrasts,costs=costs,games=len(flat),paired_deals=20,
             by_game=flat,first_difference_games={c:sum(x[c+'_first_difference'] is not None for x in output) for c in ('BC','BF','CF')})
    (HERE/'summary.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(json.dumps({k:v for k,v in doc.items() if k!='by_game'},indent=2))
if __name__=='__main__':main()
