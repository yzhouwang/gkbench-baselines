"""Select exam templates from public metadata. Never load game results or policies."""
import hashlib
import json
import sys
from collections import Counter,defaultdict
from pathlib import Path
HERE=Path(__file__).resolve().parent
WORK=HERE.parents[1]
SIX=WORK/'gkbench-six-20261201'
sys.path.insert(0,str(WORK/'gkbench-p4-20261201/reveal/bench'))
from prepare import families,old_panels,read,digest,write,CATALOG

def rows_in(x):
    if isinstance(x,dict):
        if 'id' in x and ('kind' in x or 'sha256' in x):
            yield x
        else:
            for v in x.values():yield from rows_in(v)
    elif isinstance(x,list):
        for v in x:yield from rows_in(v)

def master(name):
    f=Path('/private/tmp/gkbench-p3-rules67/GakumasCLI/ro/master/tables')/(name+'.jsonl')
    return {r['id']:r for l in f.read_text().splitlines() if (r:=json.loads(l)['decoded'])}

def main():
    qs=[q for q in read(CATALOG/'plan.json')['questions'] if q['kind']!='lesson']
    family=families(qs)
    prev=read(SIX/'confirm/panel.json')
    used=set(prev['excluded_family_union'])|{r['family'] for r in prev['questions']}
    anchored={family[r['id']] for r in read(WORK/'gkbench-p4-20261201/bench/anchored-mac/plan.json')['questions'] if r['id'] in family}
    used.update(anchored)
    research=set(old_panels())
    research.update(read(WORK/'gkbench-selective-20261201/bench/panel.json')['excluded_target_question_ids'])
    for p in ('panel.json','strong-panel.json'):
        research.update(r['id'] for r in rows_in(read(WORK/'gkbench-p4-20261201/reveal/bench'/p)))
    prior_families={family[i] for i in research if i in family}
    hosted=read(SIX/'hosted/hif-core.json')
    hostedids={v if isinstance(v,str) else v['id'] for v in hosted}
    hf={family[i] for i in hostedids}
    ids=master('IdolCard');groups=defaultdict(list);chars=master('Character')
    for q in qs:
        fid=family[q['id']]
        if fid in used:continue
        lo=read(CATALOG/'questions'/(q['id']+'.json'))
        card=ids[lo['idol_card_id']];t=card['examEffectType']['name'].removeprefix('PRODUCE_EXAM_EFFECT_TYPE_EXAM_')
        c=chars[card['characterId']]
        r={k:q[k] for k in ('id','collection','kind','round','plan','sha256')}
        r.update(family=fid,specialty=t,old_target_family=fid in prior_families,hosted_hif_family=fid in hf,
                 character=c['id'],character_name=c.get('lastName','')+c.get('firstName',''),idol=card['id'])
        groups[t].append(r)
    picks=[]
    for t in sorted(groups):
        order=sorted(groups[t],key=lambda q:(q['old_target_family'],q['hosted_hif_family'],digest('first-conflict/r67/family-v1/'+q['id'])))
        families_kept=set()
        for q in order:
            if q['family'] in families_kept:continue
            families_kept.add(q['family']);picks.append(q)
            if len(families_kept)==2:break
        assert len(families_kept)==2,(t,len(families_kept))
    picks.sort(key=lambda q:digest('first-conflict/r67/order-v1/'+q['id']))
    seen=set()
    for q in picks:
        q['seeds']=[1+int(digest(f"first-conflict/r67/fresh-seed-v1/{q['id']}/{k}")[:16],16)%(2**31-2) for k in (0,1)]
        for s in q['seeds']:
            assert s not in seen
            seen.add(s)
    assert len(picks)==12 and len({q['family'] for q in picks})==12
    doc=dict(questions=picks,rules=67,threads=2,wall_seconds_per_move=10.,logical_limit_per_move=0,
             excluded_family_union=sorted(used),specialties=prev['specialties'],
             selection='Two families per specialty. Excludes all original 24+12 six-proposal families, 75 menu-training/calibration/holdout families, 18 EB and 35 disputed-fork families, anchored panel. Prefer no older targeted family, then no hosted-core family, then a fixed question hash; counts shown per question. No use of score labels. UINet pretraining inventory unknown.',
             endpoint='Positive paired geometric score ratio over all 24 deals (GKBench VsBase). 95% exploratory paired percentile bootstrap: resample two families with replacement in each specialty and keep both deals together. Also pooled per-question ratio, arithmetic score, within-sample W/T/L, CPU/wall and cutoffs. Both deals/family fixed before execution.')
    write(HERE/'panel.json',doc)
    print(digest((HERE/'panel.json').read_text()),len(used),Counter(q['collection'] for q in picks),sum(q['old_target_family'] for q in picks),sum(q['hosted_hif_family'] for q in picks))
if __name__=='__main__':main()
