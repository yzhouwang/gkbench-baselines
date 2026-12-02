"""Stock replay, two stratified bootstrap intervals, and replayable pairing receipts."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics
import subprocess

import numpy as np
from gkbench import engine
from gkbench.referee import Referee
import run

HERE=run.HERE
ARMS=('fan','challenger')
QUESTIONS=run.read(run.PANEL)['questions']
MODEL_SHA='5895807a112ca6eec82bbe2dd252a27b140add528e1f33db841eef7c92057824'

def audited(root,q,slot,arm,cache):
    path=root/'wall'/arm/q['id']/f'{slot}.json'
    row=run.read(path)
    assert (row['scope_sha256'], row['id'], row['seed'], row['arm'], row['threads'])==(run.PANEL_SHA,q['id'],q['seeds'][slot],arm,2)
    assert row['replay_verified'] and row['finished'] and row['model_sha256']==MODEL_SHA
    assert row['policy_manifest_sha256']==run.runner.sha(run.freeze(arm))
    key=str(path.relative_to(HERE))
    fp=run.runner.sha(path)
    if cache.get(key)!=fp:
        cfg=run.runner.P3/'questions'/f"{q['id']}.json"
        assert run.runner.sha(cfg)==q['sha256']
        ref=Referee(run.read(cfg),row['seed'])
        for idx,m in enumerate(row['moves']):
            action=tuple(m['action'])
            assert not ref.finished and action in ref.legal(),(key,idx,action)
            ref.step(action)
        assert ref.finished and ref.score==row['score'],key
        cache[key]=fp
    return row

def costs(games):
    costs=Counter()
    elapsed=[]
    for row in games:
        for m in row['moves']:
            elapsed.append(m['seconds'])
            for k,v in m['metrics'].items():
                if isinstance(v,(int,float)):
                    costs[k]+=v
    return dict(games=len(games),moves=len(elapsed),cpu=costs['policy_cpu_seconds'],wall=sum(elapsed),
                p95=float(np.quantile(elapsed,.95)),soft_cutoff=costs['cutoff'],hard_timeout=costs['hard_timeout'],mean_score=statistics.mean(g['score'] for g in games))

def effects(rows,slots):
    logs=defaultdict(lambda:defaultdict(list))
    for r in rows:
        a,b=r['challenger'],r['fan']
        logs[r['specialty']][r['family']].append(math.log(a/b) if min(a,b)>0 else math.nan)
    cube=np.array([[l for _,l in sorted(z.items())] for _,z in sorted(logs.items())])
    assert cube.shape==(6,4,slots)
    rng=np.random.default_rng(20261202)
    # Each paired deal follows its family; whole families are resampled within specialty.
    n=30000
    draws=rng.integers(4,size=(n,6,4,1))
    blocks=np.take_along_axis(cube[None],draws,axis=2)
    samples=rng.integers(slots,size=(n,6,4,slots))
    nested=np.take_along_axis(blocks,samples,axis=3)
    def interval(samples):
        return [float(x) for x in 100*np.expm1(np.quantile(np.nanmean(samples,axis=(1,2,3)),[.0125,.9875]))]
    def point(rows):
        p=[r for r in rows if min(r['challenger'],r['fan'])>0]
        a=statistics.mean(r['challenger'] for r in rows)
        b=statistics.mean(r['fan'] for r in rows)
        return dict(point_pct=100*math.expm1(statistics.mean(math.log(r['challenger']/r['fan']) for r in p)) if p else None,
                    positive_pairs=len(p),total_pairs=len(rows),win=sum(r['challenger']>r['fan'] for r in rows),
                    tie=sum(r['challenger']==r['fan'] for r in rows),loss=sum(r['challenger']<r['fan'] for r in rows),
                    macro_arithmetic_pct=100*(a/b-1) if b else None,fan_mean=b,challenger_mean=a)
    return dict(**point(rows),family_ci_pct=interval(blocks),nested_ci_pct=interval(nested),
                specialty={t:point([r for r in rows if r['specialty']==t]) for t in sorted(logs)})

def repo_sha(path):
    return subprocess.check_output(['git','-C',str(path),'rev-parse','HEAD'],text=True).strip()

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--slots',type=int,default=4)
    ap.add_argument('--solo',action='store_true')
    a=ap.parse_args()
    assert 1<=a.slots<=8 and (HERE/'nomination.json').exists()
    root=HERE/('solo' if a.solo else 'receipts')
    engine.setup()
    kernel=Path(engine.native()[0].lib._name).resolve()
    assert kernel.name=='libgkmscore.dylib' and engine.provenance()['rules_version']==67
    stock_sha=run.runner.sha(kernel)
    cachepath=HERE/('stock-audit-solo.json' if a.solo else 'stock-audit.json')
    cache=run.read(cachepath) if cachepath.exists() else {}
    assert cache.get('stock_sha256',stock_sha)==stock_sha
    checks=cache.setdefault('receipts',{})
    rows=[]; games=defaultdict(list); by_host=defaultdict(lambda:defaultdict(list))
    questions=QUESTIONS
    if a.solo:
        from solo import picks
        questions=picks()
    for q in questions:
        for slot in range(1 if a.solo else a.slots):
            docs=[audited(root,q,slot,arm,checks) for arm in ARMS]
            baseline,challenger=docs
            assert baseline['host']==challenger['host'] and baseline['machine']==challenger['machine']
            assert baseline['kernel_sha256']==challenger['kernel_sha256']
            assert baseline['sources']==challenger['sources']
            row={k:q[k] for k in ('id','family','specialty','round','host')}
            row.update(slot=slot,seed=q['seeds'][slot])
            for arm,doc in zip(ARMS,docs):
                games[arm].append(doc);by_host[doc['host']][arm].append(doc)
                row[arm]=doc['score']
            rows.append(row)
    cache['stock_sha256']=stock_sha
    run.ORIGINAL_WRITE(cachepath,cache)
    base=dict(slots=1 if a.solo else a.slots,pairs=len(rows),stock_sha256=stock_sha,
              baseline_sha256=run.runner.sha(run.freeze('fan')),challenger_sha256=run.runner.sha(run.freeze('challenger')),
              sdk=repo_sha('/private/tmp/gkbench-p3-sdk-20261201'),rules_engine=repo_sha('/private/tmp/gkbench-p3-rules67'),
              stats={a:costs(v) for a,v in games.items()},hosts={h:{a:costs(v) for a,v in m.items()} for h,m in by_host.items()})
    if a.solo:
        run.ORIGINAL_WRITE(HERE/'solo-timing.json',base)
        return
    result=effects(rows,a.slots)
    base['effects']=result
    base['clear_lift']=(result['point_pct']>=2 and result['family_ci_pct'][0]>0 and result['nested_ci_pct'][0]>0
                        and not any(c['hard_timeout'] for c in base['stats'].values()))
    with (HERE/'paired.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    run.ORIGINAL_WRITE(HERE/'summary.json',base)
    print(json.dumps({k:v for k,v in result.items() if k!='specialty'}),flush=True)

if __name__=='__main__':main()
