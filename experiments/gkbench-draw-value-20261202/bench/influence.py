"""Case-deletion sensitivity; maintain equal weights among the original five collections."""
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean
import math

HERE=Path(__file__).resolve().parent

def point(rows):
    groups=defaultdict(lambda:defaultdict(list))
    for r in rows:
        if r['log_ratio']:groups[r['collection']][r['family']].append(float(r['log_ratio']))
    assert len(groups)==5
    return 100*math.expm1(mean(mean(mean(values) for values in families.values()) for families in groups.values()))

def span(values):
    return [min(values),max(values)]

def main():
    with (HERE/'scores.csv').open() as f:
        rows=list(csv.DictReader(f))
    positive=[r for r in rows if r['log_ratio']]
    highest=max(positive,key=lambda r:float(r['log_ratio']))
    lowest=min(positive,key=lambda r:float(r['log_ratio']))
    family_ids=sorted({r['family'] for r in positive})
    drop_families={fid:point([r for r in positive if r['family']!=fid]) for fid in family_ids}
    games={}
    for side,r in [('largest',highest),('smallest',lowest)]:
        games[side]=dict(id=r['id'],seed=int(r['seed']),collection=r['collection'],reference_score=int(r['reference_score']),
                         draw_score=int(r['draw_score']),ratio=math.exp(float(r['log_ratio'])),drop_game_pct=point([x for x in positive if x is not r]),drop_family_pct=drop_families[r['family']])
    out=dict(primary=point(rows),extremes=games,drop_one_family_range_pct=span(drop_families.values()),drop_one_family_pct=drop_families)
    (HERE/'influence.json').write_text(json.dumps(out,indent=2)+'\n')

if __name__=='__main__':main()
