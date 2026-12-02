"""Estimate public-policy signed charges across independent games, keeping no-recycle openings."""
import json
from collections import Counter,defaultdict
import numpy as np
from card_value import HERE

def stat(rows,col,fam_groups):
    by={f:[r for r in rows if r['family']==f] for c,fs in fam_groups.items() for f in fs}
    rng=np.random.default_rng(17761002);chunks=[];means=[]
    for c,fs in fam_groups.items():
        group=np.array([[col(r) for r in by[f]] for f in fs])
        means.extend(group.mean(axis=1))
        draws=rng.integers(len(fs),size=(5000,len(fs),1))
        seeds=rng.integers(group.shape[1],size=(5000,len(fs),group.shape[1]))
        chunks.append(group[draws,seeds].mean(axis=2))
    return dict(mean=float(np.mean(means)),ci=np.quantile(np.concatenate(chunks,axis=1).mean(axis=1),[.025,.975]).tolist())

def main():
    rows=[json.loads(s) for f in ['drift-games.jsonl','drift-extra-games.jsonl'] for s in (HERE/f).open()]
    assert len(rows)==1920 and not any('error' in r for r in rows)
    d=json.loads((HERE/'drift-design.json').read_bytes())
    qpath=HERE.parents[1]/d['source'];qs=json.loads(qpath.read_bytes())['questions'];by=defaultdict(list)
    for f in d['families']:by[next(q['collection'] for q in qs if q['family']==f)].append(f)
    result={}
    for m in d['policies']:
        sub=[r for r in rows if r['policy']==m];assert len(sub)==960
        result[m]=dict(games=len(sub),events=sum(r['events'] for r in sub),games_without_events=sum(r['events']==0 for r in sub),
                       decisions=sum(r['decisions'] for r in sub),penalty_unit_per_game=stat(sub,lambda r:r['unit'],by),
                       penalty_raw_per_game=stat(sub,lambda r:r['raw'],by),
                       penalty_fraction_of_opening_scale=stat(sub,lambda r:r['raw']/r['scale0'],by),
                       strata={s:dict(events=sum(r[s][0] for r in sub),charge_unit_per_game=stat(sub,lambda r:r[s][1],by)) for s in ['play','end','drink','early','late']})
    (HERE/'drift-summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print({m:{k:v for k,v in r.items() if k!='strata'} for m,r in result.items()})
if __name__=='__main__':main()
