"""Replay the original 19 paired games and the separately labelled recovery sensitivity."""
import argparse
import csv
import json
import math
from pathlib import Path
import numpy as np
from verify_games import HERE,ROOT,Referee,engine,read,sha,stock

ARMS=('F','B','C')
MISSING=('AS-FQ4W53WN',0)

def relative(a,b):
    return math.log(a)-math.log(b) if min(a,b)>0 else None

def analyze(scope):
    folder=HERE/scope
    folder.mkdir(exist_ok=True)
    panel=read(HERE/'panel.json')['questions']
    engine.setup()
    assert engine.provenance()['rules_version']==67 and Path(engine.native()[0].lib._name).resolve()==stock.resolve()
    model_sha=read(HERE/'freeze.json')['model_onnx'];receipts=[]
    scores={};replay=[];rows=[];times={a:[] for a in ARMS}
    for q in panel:
        cfg=ROOT/'gkbench-p3-full-20261201/questions'/(q['id']+'.json')
        assert sha(cfg)==q['sha256']
        for slot,seed in enumerate(q['seeds']):
            failed=(q['id'],slot)==MISSING
            if failed and scope=='original':
                assert all(not (HERE/'receipts/wall'/a/q['id']/'0.json').exists() for a in ARMS)
                continue
            src=HERE/('recovery' if failed else '')/'receipts/wall'
            row=dict(id=q['id'],family=q['family'],collection=q['collection'],slot=slot,seed=seed,recovery=failed)
            traces={};indexes={}
            for a in ARMS:
                p=src/a/q['id']/f'{slot}.json';d=read(p);ms=d['moves']
                assert d['arm']==a and seed==d['seed'] and d['id']==q['id'] and d['finished']
                assert d['kernel_sha256']==read(HERE/'freeze.json')['runtime_kernel'] and d['scope_sha256']==sha(HERE/'panel.json')
                ref=Referee(read(cfg),seed)
                for m in ms:
                    action=tuple(m['action'])
                    assert action in ref.legal()
                    ref.step(action)
                assert ref.finished and ref.score==d['score']
                paths=tuple(tuple(m['action']) for m in ms);traces[a]=paths
                f=[i for i,z in enumerate(ms) if z['metrics'].get('natural_setup')]
                n=[i for i,z in enumerate(ms) if z['metrics'].get('intervention') or z['metrics'].get('intervention_failed')]
                r=[i for i,z in enumerate(ms) if z['metrics'].get('native_recovery')]
                assert len(f)<=1 and len(n)<=1 and (not failed or r)
                if n:assert f and f[0]<n[0]
                indexes[a]=n[0] if n else None
                free=[z for z in ms if z['metrics'].get('legal_count',0)>1]
                stats=dict(arm=a,id=q['id'],slot=slot,score=d['score'],recovery=failed,model=model_sha,
                   moves=len(ms),free=len(free),cpu=sum(z['metrics'].get('policy_cpu_seconds',0) for z in ms),
                   wall=sum(z['seconds'] for z in ms),overrun=sum(bool(z['metrics'].get('hard_timeout')) for z in ms),
                   soft=sum(bool(z['metrics'].get('cutoff')) for z in ms),setups=len(f),interventions=len(n),
                   complete=sum(z['metrics'].get('replan',{}).get('full_comparison',0) for z in ms),
                   changed_menu=sum(z['metrics'].get('replan',{}).get('menu_changed',False) for z in ms),
                   native_recovery_steps=r)
                times[a].extend(z['seconds'] for z in free);receipts.append(stats)
                replay.append(dict(path=str(p.relative_to(HERE)),sha256=sha(p),moves=len(ms),final_score=ref.score))
                row.update({a+'_score':d['score'],a+'_cpu':stats['cpu'],a+'_wall':stats['wall'],
                            a+'_setup':f[0] if f else None,a+'_branch':indexes[a],a+'_recoveries':len(r)})
            for a,b in [('B','F'),('C','F'),('B','C')]:
                x=traces[a];y=traces[b]
                i=next((i for i,(u,v) in enumerate(zip(x,y)) if u!=v),None)
                assert i is not None or x==y
                j=indexes[a]
                row[a+b+'_first_diff']=i
                row[a+b+'_intervention_diff']=(x[j]!=y[j]) if j is not None and (i is None or i>=j) else None
                row[a+b+'_prefix_mismatch']=i is not None and (j is None or i<j)
            rows.append(row)
            scores[q['id'],slot]={a:row[a+'_score'] for a in ARMS}
    assert len(rows)==(19 if scope=='original' else 20)
    boot=np.random.default_rng(325031)
    # Same family draws for all contrasts; replacement slots choose uniformly among valid pairs in each family.
    f=boot.integers(0,2,size=(20000,5,2,1));s=boot.integers(0,2,size=(20000,5,2,2))
    c=np.arange(5)[None,:,None,None]
    contrasts={}
    for a,b in [('B','F'),('C','F'),('B','C')]:
        diffs=np.full((5,2,2),np.nan)
        for i,q in enumerate(panel):
            vals=[relative(d[a],d[b]) for (qid,slot),d in scores.items() if qid==q['id']]
            vals=[v for v in vals if v is not None]
            if vals:diffs[i//2,i%2]=[vals[j%len(vals)] for j in range(2)]
        rd=np.array([x[a]-x[b] for x in scores.values()])
        pct=np.expm1(np.nanmean(diffs));interval=np.nanpercentile(np.expm1(np.nanmean(diffs[c,f,s],axis=(1,2,3))),[2.5,97.5])
        contrasts[a+'/'+b]=dict(ratio_delta=pct,ci=list(interval),wins=int((rd>0).sum()),ties=int((rd==0).sum()),losses=int((rd<0).sum()),
          raw_mean_delta=float(rd.mean()),nonpositive_pairs=sum(min(d[a],d[b])<=0 for d in scores.values()),
          changed_on_intervention=sum(x[a+b+'_intervention_diff'] is True for x in rows),
          changed_trajectory=sum(x[a+b+'_first_diff'] is not None for x in rows),
          prefix_mismatches=sum(x[a+b+'_prefix_mismatch'] for x in rows))
    costs={}
    for a in ARMS:
        ds=[r for r in receipts if r['arm']==a]
        cost={k:sum(x[k] for x in ds) for k in ('cpu','wall','moves','free','overrun','soft','setups','interventions','complete','changed_menu')}
        cost['native_recoveries']=sum(len(x['native_recovery_steps']) for x in ds)
        cost['nonforced_wall_p50_p95_max']=list(np.quantile(times[a],[.5,.95,1.]))
        cost['raw_mean']=sum(x['score'] for x in ds)/len(ds)
        costs[a]=cost
    summary=dict(scope=scope,original_failed_deal=MISSING,paired_games=len(rows),families=len(panel),contrasts=contrasts,costs=costs,
                 verified_games=len(replay),verified_moves=sum(x['moves'] for x in replay))
    (folder/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    (folder/'stock-replay.json').write_text(json.dumps(dict(stock_kernel=sha(stock),receipts=replay,by_arm=receipts),indent=2)+'\n')
    with (folder/'scores.csv').open('w',newline='') as out:
        w=csv.DictWriter(out,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print(json.dumps(summary,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('scope',choices=('original','with-recovery'));analyze(p.parse_args().scope)
