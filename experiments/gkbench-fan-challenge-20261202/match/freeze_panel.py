"""Select questions from metadata, without reading any score or decision file."""
from collections import Counter, defaultdict
from pathlib import Path
import sys
import json

HERE=Path(__file__).resolve().parent
WORK=HERE.parents[1]
sys.path.insert(0,str(WORK/'gkbench-p4-20261201/reveal/bench'))
from prepare import CATALOG, read, write, digest, families

def main():
    catalog=[q for q in read(CATALOG/'plan.json')['questions'] if q['kind']!='lesson']
    family=families(catalog)
    primary,secondary,previous=[read(WORK/p/'panel.json') for p in
        ('gkbench-six-20261201/bench','gkbench-six-20261201/confirm','gkbench-first-conflict-20261202/match')]
    excluded={q['family'] for d in (primary,secondary,previous) for q in d['questions']}
    older=set(previous['excluded_family_union'])
    old_seeds={s for d in (primary,secondary,previous) for q in d['questions'] for s in q['seeds']}
    old_seeds.update(q['seed'] for q in catalog)
    table=Path('/private/tmp/gkbench-p3-rules67/GakumasCLI/ro/master/tables/IdolCard.jsonl')
    idols={c['id']:c for line in table.read_text().splitlines() if (c:=json.loads(line)['decoded'])}
    groups=defaultdict(list)
    for q in catalog:
        fid=family[q['id']]
        if q['collection']!='hif' or fid in excluded:
            continue
        card=idols[read(CATALOG/'questions'/f"{q['id']}.json")['idol_card_id']]
        specialty=card['examEffectType']['name'].removeprefix('PRODUCE_EXAM_EFFECT_TYPE_EXAM_')
        groups[specialty].append({k:q[k] for k in ('id','collection','kind','round','plan','sha256')}
                                |dict(family=fid,specialty=specialty,character=card['characterId'],idol=card['id']))
    picks=[]
    for specialty,items in sorted(groups.items()):
        local=set()
        for q in sorted(items,key=lambda q:(q['family'] in older,digest('fan-challenge-r67-dec2-v1/'+q['id']))):
            if q['family'] in local:
                continue
            local.add(q['family'])
            q['host']='mac' if len(local)==1 else 'lan'
            q['seeds']=[1+int(digest(f"fan-challenge-sealed-seeds-v1/{q['id']}/{i}")[:16],16)%(2**31-2) for i in range(8)]
            picks.append(q)
            if len(local)==4:break
        assert len(local)==4,(specialty,len(local))
    picks.sort(key=lambda q:digest('fan-challenge-order-v1/'+q['id']))
    fresh=[s for q in picks for s in q['seeds']]
    assert len(picks)==len({q['family'] for q in picks})==24 and len(set(fresh))==192
    assert not old_seeds.intersection(fresh)
    doc=dict(questions=picks,threads=2,rules=67,wall_seconds_per_move=10,logical_limit_per_move=0,
             specialties=secondary['specialties'],excluded_families=sorted(excluded),
             selection='HIF only; 4 distinct families per specialty. Exclude primary 24, secondary 12 and previous 12. Prefer families outside older first-conflict exclusions, then SHA-256 order. Prior pretrained model exposure unknown.',
             overlap_with_older_family_exclusions=sum(q['family'] in older for q in picks),
             cutoff='2026-12-02T16:08:00+08:00',primary_candidate='challenger.py:Challenger, frozen using separate development data only',
             endpoint='Eight fresh deals per family. If interrupted at cutoff, take the largest complete seed-slot prefix across all 24 families. If zero slots complete, report incomplete only. Baseline first or interleaved, two threads and 10s/action on same host per pair. Primary ratio from positive matched scores, 95% percentile bootstrap families within specialty, and a second nested bootstrap also sampling paired deals within each family. Clear improvement requires >=2%, both lower endpoints above zero, successful replay and no hard failures. No tuning on confirmation results.')
    write(HERE/'panel.json',doc)
    print(digest((HERE/'panel.json').read_text()),doc['overlap_with_older_family_exclusions'],Counter(q['host'] for q in picks))

if __name__=='__main__':main()
