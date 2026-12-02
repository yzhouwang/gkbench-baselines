"""Independent, stage-balanced HIF Anomaly panel; reads metadata only."""
from collections import Counter
from pathlib import Path
import sys
import json

HERE=Path(__file__).resolve().parent
WORK=HERE.parents[1]
sys.path.insert(0,str(WORK/'gkbench-p4-20261201/reveal/bench'))
from prepare import read,write,digest,CATALOG,families

def main():
    catalog=[q for q in read(CATALOG/'plan.json')['questions'] if q['kind']!='lesson']
    fm=families(catalog)
    old=[read(WORK/p/'panel.json') for p in ('gkbench-six-20261201/bench','gkbench-six-20261201/confirm','gkbench-first-conflict-20261202/match',
          'gkbench-fan-challenge-20261202/match','gkbench-fan-validated-20261202/match')]
    excluded={q['family'] for p in old for q in p['questions']}
    oldseed={s for p in old for q in p['questions'] for s in q['seeds']}|{q['seed'] for q in catalog}
    table=Path('/private/tmp/gkbench-p3-rules67/GakumasCLI/ro/master/tables/IdolCard.jsonl')
    cards={c['id']:c for line in table.read_text().splitlines() if (c:=json.loads(line)['decoded'])}
    items=[]
    for q in catalog:
        if q['collection']!='hif' or fm[q['id']] in excluded:continue
        card=cards[read(CATALOG/'questions'/f"{q['id']}.json")['idol_card_id']]
        t=card['examEffectType']['name'].split('_EXAM_')[-1]
        if t in ('CONCENTRATION','FULL_POWER'):
            items.append({k:q[k] for k in ('id','kind','plan','collection','sha256','round')}|dict(family=fm[q['id']],specialty=t,
                         character=card['characterId'],idol=card['id']))
    picks=[];used=set()
    for specialty in ('CONCENTRATION','FULL_POWER'):
        # First reserve eight finals. Then reserve eight unique mids, favoring equal mid1/mid2 coverage.
        for stage in ('final','mid'):
            seen=Counter()
            for j in range(8):
                options=[q for q in items if q['specialty']==specialty and q['family'] not in used and q['round'].startswith(stage)]
                q=min(options,key=lambda q:(seen[q['round']],digest('anomaly-family-v1/'+q['id'])))
                used.add(q['family']);seen[q['round']]+=1
                q['host']='mac' if j in (1,5) else 'lan'
                q['seeds']=[1+int(digest(f"anomaly-exclusive-deal-v1/{q['id']}/{i}")[:16],16)%(2**31-2) for i in range(8)]
                picks.append(q)
    picks.sort(key=lambda q:digest('anomaly-order-v1/'+q['id']))
    fresh=[s for q in picks for s in q['seeds']]
    assert len(set(fresh))==256 and not oldseed.intersection(fresh)
    assert len(used)==32 and not used.intersection(excluded)
    spec={'CONCENTRATION':'强气','FULL_POWER':'全力'}
    doc=dict(questions=picks,excluded_families=sorted(excluded),specialties=spec,rules=67,threads=2,wall_seconds_per_move=10,logical_limit_per_move=0,
        selection='HIF Anomaly only. 16 distinct families per specialty. Eight final and eight mid exams within each. Four Mac, twelve LAN per specialty, split equally by stage. Exclude all five previous panels including the unopened 24-family all-collection confirmation. Eight independently hashed new true seeds per family.',
        cutoff='2026-12-02T16:08:00+08:00',
        endpoint='Largest complete slot prefix across all 32 families by cutoff. Estimate positive paired geometric score ratio. Percentile bootstrap separately within each specialty (16 families sampled per specialty), with a second bootstrap additionally resampling paired seeds within families. Two-sided 97.5% intervals. Claim if point >=2%, both lower endpoints strictly >0, every trajectory stock-replays and zero hard failures. One frozen challenger only.')
    write(HERE/'panel.json',doc)
    print(digest((HERE/'panel.json').read_text()),len(excluded),Counter((q['specialty'],q['round']) for q in picks))
if __name__=='__main__':main()
