"""Synthesize independently selected panels at equal family weight; audit frozen raw receipts."""
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/"bench"))
from report import summarize_scores,policy_times

def read(p):return json.loads(p.read_bytes())
def pct(logscore):return float(100*np.expm1(logscore))

def combine():
    source=[(HERE/'bench',HERE/'bench/panel.json'),(HERE/'replication',HERE/'fanbench/panel.json')]
    families=set();seeds=set();cells=defaultdict(list)
    for base,pp in source:
        panel=read(pp)["questions"]
        assert not families.intersection(q['family'] for q in panel)
        families.update(q['family'] for q in panel)
        for q in panel:
            for i,seed in enumerate(q['seeds']):
                assert seed not in seeds
                seeds.add(seed)
                docs={}
                for arm in ("on","off","fan"):
                    path=base/"receipts/wall"/arm/q["id"]/f"{i}.json"
                    if path.exists():
                        d=read(path)
                        assert d['finished'] and d['seed']==seed and d['replay_verified']
                        docs[arm]=d
                for a,b in [('on','off'),('on','fan'),('off','fan')]:
                    if a in docs and b in docs:cells[a+'/'+b].append((q,i,docs[a],docs[b]))
    out={}
    for tag,rows in cells.items():
        stat=summarize_scores(rows)
        a,b=(policy_times([r[n] for r in rows]) for n in (2,3))
        metric='scorer_lifetime_cpu_s' if a['hard'] or b['hard'] else 'decision_cpu_s'
        stat.update(cpu_pct=100*(a[metric]/b[metric]-1),cpu_metric=metric)
        out[tag]=stat
    return dict(all_families=len(families),all_openings=len(seeds),pairs=out)

def cross_host_baseline():
    qs=read(HERE/'fanbench/panel.json')['questions']
    stats=dict(same_scores=0,same_paths=0,paired=0,missing=[],differences=[])
    for q in qs:
        for i in range(len(q['seeds'])):
            paths=[HERE/d/'receipts/wall/fan'/q["id"]/f"{i}.json" for d in ('replication','fanbench')]
            if not all(p.exists() for p in paths):
                stats['missing'].append([q['id'],i])
                continue
            mac,linux=map(read,paths)
            assert mac['seed']==linux['seed']==q['seeds'][i]
            same=mac['score']==linux['score']
            routes=[[m['action'] for m in row['moves']] for row in (mac,linux)]
            same_path=(routes[0]==routes[1])
            assert not same_path or same
            stats['paired']+=1
            stats['same_scores']+=same
            stats['same_paths']+=same_path
            if not same_path:
                stats['differences'].append(dict(id=q['id'],slot=i,mac=mac['score'],linux=linux['score']))
    return stats

def first_changes():
    audit=read(HERE/'first-change/stock-audit.json')
    qs=read(HERE/'bench/panel.json')['questions']
    cols=list(dict.fromkeys(q['collection'] for q in qs))
    out={}
    for mode,indices in [('natural',[-1]),('conditional',[0,1,2,3])]:
        differences=[];changed=CounterData();meta=defaultdict(int)
        grouped={}
        for c in cols:
            family_rows=[]
            for q in (v for v in qs if v['collection']==c):
                deals=[]
                for slot in (0,1):
                    values=[]
                    for j in indices:
                        r=read(HERE/'first-change'/f"{q['id']}-{slot}"/f'{j}.json')
                        if r['identical']:
                            values.append(0.);continue
                        on,off=r['scores']['on'],r['scores']['off']
                        values.append(math.log1p(on)-math.log1p(off))
                        meta['raw_diff']+=on-off
                        meta['materialized']+=1
                        meta['hard']+=sum(x['overruns'] for x in r['runs'].values())
                        meta['soft']+=sum(x['cutoffs'] for x in r['runs'].values())
                        meta['pinned_cells']+=int(bool(r.get('order_audit') and r['order_audit']['constrained']))
                    deals.append(values)
                    if not r['identical']:changed.add(q['family'],np.mean(values))
                family_rows.append(deals)
            grouped[c]=pct(np.mean(family_rows));differences.append(family_rows)
        x=np.asarray(differences)
        nc,nf,nd,ns=x.shape
        rng=np.random.default_rng(71231);ests=[]
        ci=np.arange(nc)[None,:,None,None,None]
        for _ in range(40):
            fi=rng.integers(nf,size=(500,nc,nf,1,1))
            di=rng.integers(nd,size=(500,nc,nf,nd,1))
            si=rng.integers(ns,size=(500,nc,nf,nd,ns))
            ests.extend(x[ci,fi,di,si].mean(axis=(1,2,3,4)))
        out[mode]=dict(pct=pct(x.mean()),ci_pct=[pct(z) for z in np.quantile(ests,[.025,.975])],
                       wins=int((x>0).sum()),ties=int((x==0).sum()),losses=int((x<0).sum()),
                       different_screens=changed.n,different_families=len(changed.fams),
                       by_collection=grouped,mean_raw_difference=meta['raw_diff']/x.size,**meta)
    out['stock_audit']=audit
    return out

class CounterData:
    def __init__(self):self.n=0;self.fams=set()
    def add(self,f,v):self.n+=1;self.fams.add(f)

if __name__=='__main__':
    if sys.argv[1]=='combine':
        out=combine();out["stock_baseline_cross_platform"]=cross_host_baseline(); path=HERE/'combined.json'
    else:
        out=first_changes(); path=HERE/'first-change/summary.json'
    path.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
    print(path)
