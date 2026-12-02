"""Descriptive coverage and family influence after the frozen primary comparison."""
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
import statistics

HERE=Path(__file__).resolve().parent
def pct(xs):
    return round(100*math.expm1(statistics.mean(xs)),4) if xs else None
def main():
    panel=json.loads((HERE/'match/panel.json').read_bytes())
    q={r['id']:r for r in panel['questions']}
    with (HERE/'match/paired.csv').open() as f:rows=list(csv.DictReader(f))
    families=defaultdict(list)
    by_character=defaultdict(list)
    by_round=defaultdict(list)
    by_idol=defaultdict(list)
    by_spec=defaultdict(list)
    previous=json.loads((HERE.parent/"gkbench-first-conflict-20261202/match/panel.json").read_bytes())
    old=set(previous["excluded_family_union"])
    outside_old=[]
    valid=[]
    zeros=Counter()
    for row in rows:
        a=int(row['challenger']);b=int(row['fan'])
        zeros[str((a==0,b==0))]+=1
        if min(a,b)<=0:continue
        delta=math.log(a/b);r=q[row['id']]
        valid.append(delta)
        if r['family'] not in old: outside_old.append(delta)
        families[r['family']].append(delta)
        by_character[r['character']].append(delta)
        by_round[r['round']].append(delta)
        by_idol[r['idol']].append(delta)
        by_spec[r['specialty']].append(delta)
    effects={g:pct(v) for g,v in families.items()}
    drop={g:pct([x for h,v in families.items() if h!=g for x in v]) for g in families}
    def groups(m):return {k:dict(pairs=len(v),geo_pct=pct(v)) for k,v in sorted(m.items())}
    truth=json.loads((HERE/'match/summary.json').read_bytes())
    assert abs(pct(valid)-truth['effects']['point_pct'])<.0001
    rounds=Counter(q[r['id']]['round'] for r in rows)
    res=dict(all_pairs=len(rows),all_families=len({r['family'] for r in rows}),cards=len({r['idol'] for r in q.values()}),characters=len({r['character'] for r in q.values()}),
             zero_pattern=tuple(sorted(zeros.items())),all_round_pairs=rounds,informative_families=len(families),positive_families=sum(x>0 for x in effects.values()),neutral_families=sum(x==0 for x in effects.values()),negative_families=sum(x<0 for x in effects.values()),
             older_overlap_families=len({r['family'] for r in q.values()} & old),excluding_old_positive_pairs=len(outside_old),excluding_old_geo_pct=pct(outside_old),
             geometric_pct=pct(valid),equal_nonzero_family_geo_pct=pct([statistics.mean(x) for x in families.values()]),
             omit_one_family_range_pct=[min(drop.values()),max(drop.values())],by_family=effects,by_character=groups(by_character),by_exam_stage=groups(by_round),by_idol_card=groups(by_idol),by_specialty=groups(by_spec))
    (HERE/'sensitivity.json').write_text(json.dumps(res,indent=2,ensure_ascii=False)+'\n')
    print({k:v for k,v in res.items() if not k.startswith('by_')})
if __name__=='__main__':main()
