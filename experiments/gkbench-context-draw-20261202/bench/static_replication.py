"""Describe replication of static draw pricing across the two disjoint seed panels."""
import csv
import json
import math
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
OLD=HERE.parents[1]/'gkbench-draw-value-20261202/bench'
sys.path.insert(0,str(OLD))
from analyze import summarize

def load(path,a,b):
    with path.open() as f:
        rows=list(csv.DictReader(f))
    for r in rows:
        x,y=int(r[a]),int(r[b])
        yield dict(family=r['family'],collection=r['collection'],seed=int(r['seed']),draw_score=x,reference_score=y,
                   positive=min(x,y)>0,log_ratio=math.log(x/y) if min(x,y)>0 else None)

def main():
    old=list(load(OLD/'scores.csv','draw_score','reference_score'))
    new=list(load(HERE/'scores.csv','draw_score','fan_score'))
    assert len(old)==len(new)==186 and {r['family'] for r in old}=={r['family'] for r in new}
    assert not {r['seed'] for r in old}&{r['seed'] for r in new}
    combined=sorted(old+new,key=lambda r:(r['collection'],r['family'],r['seed']))
    record={'previous':summarize(old),'fresh':summarize(new),'combined_exploratory':summarize(combined),
            'note':'Per-family 12 independent opening seeds on the same 31 families. Two-wave descriptive summary of static vs stock only.'}
    (HERE/'static-replication.json').write_text(json.dumps(record,indent=2)+'\n')
    for tag in ('previous','fresh','combined_exploratory'):print(tag,record[tag]['pct'],record[tag]['ci_pct'])
if __name__=='__main__':main()
