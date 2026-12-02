"""Select disjoint questions with metadata and seal deal seeds before any new terminal score."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
WORK=HERE.parent
sys.path.insert(0,str(WORK/'gkbench-p4-20261201/reveal/bench'))
from prepare import CATALOG,COLLECTIONS,digest,families,read,write

def main():
    catalog=[q for q in read(CATALOG/'plan.json')['questions'] if q['kind']!='lesson']
    fam=families(catalog)
    prior=[read(WORK/p/'panel.json')['questions'] for p in
           ('gkbench-six-20261201/bench','gkbench-six-20261201/confirm','gkbench-first-conflict-20261202/match',
            'gkbench-fan-challenge-20261202/match','gkbench-fan-validated-20261202/match','gkbench-anomaly-confirm-20261202/match')]
    historical=read(WORK/'gkbench-p4-20261201/reveal/bench/panel.json')['split']
    prior.extend(historical.values())
    excluded={fam[q['id']] for group in prior for q in group}
    seeds={s for group in prior for q in group for s in q['seeds']}|{q['seed'] for q in catalog}
    table=Path('/private/tmp/gkbench-p3-rules67/GakumasCLI/ro/master/tables/IdolCard.jsonl')
    idols={c['id']:c for line in table.read_text().splitlines() if (c:=json.loads(line)['decoded'])}
    groups={c:[] for c in COLLECTIONS}
    for q in catalog:
        if fam[q['id']] in excluded or q['collection'] not in groups:continue
        card=idols[read(CATALOG/'questions'/f"{q['id']}.json")['idol_card_id']]
        groups[q['collection']].append(dict(**{k:q[k] for k in ('id','kind','collection','round','plan','sha256')},
                  family=fam[q['id']],specialty=card['examEffectType']['name'].rsplit('_EXAM_',1)[-1]))
    used=set();total=Counter();picks=[]
    for c in COLLECTIONS:
        plans=Counter(); stages=Counter()
        for i in range(4):
            eligible=[q for q in groups[c] if q['family'] not in used]
            q=min(eligible,key=lambda q:(plans[q['plan']],total[q['specialty']],stages[q['round']],digest('replan-ablation-v1/'+q['id'])))
            plans[q['plan']]+=1;total[q['specialty']]+=1;stages[q['round']]+=1;used.add(q['family'])
            q['seeds']=[int(digest(f"replan-natural-v1:{q['id']}:{j}")[:12],16)%(2**31-2)+1 for j in range(4)]
            q['host']='mac' if i==0 else 'lan'
            picks.append(q)
    s=[s for q in picks for s in q['seeds']]
    assert len(used)==20 and len(set(s))==80 and not set(s)&seeds
    write(HERE/'panel.json',dict(questions=picks,excluded_families=sorted(excluded),rules=67,
          window_start_nonforced=[0,2,5,9],conditional_deals=8,selection_worlds=4,
          expected='20 families from 5 collections, 4 fresh deals per family. All 80 are retained; exam only.',
          endpoint='Paired log1p terminal utility after the first eligible public setup. B vs C is primary; B vs A secondary. Misses and agreements contribute zero.'))
    print(len(used),len(s),total)
if __name__=='__main__':main()
