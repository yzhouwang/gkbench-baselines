"""An independent cross-collection exam confirmation set selected from metadata."""
import sys
import json
from collections import Counter,defaultdict
from pathlib import Path
HERE=Path(__file__).resolve().parent
WORK=HERE.parents[1]
sys.path.insert(0,str(WORK/'gkbench-p4-20261201/reveal/bench'))
from prepare import CATALOG,read,write,digest,families
def main():
    qlist=[q for q in read(CATALOG/'plan.json')['questions'] if q['kind']!='lesson']
    f=families(qlist)
    first=read(WORK/'gkbench-fan-challenge-20261202/match/panel.json')
    excluded=set(first['excluded_families'])|{q['family'] for q in first['questions']}
    avoid={seed for q in first['questions'] for seed in q['seeds']}|{q['seed'] for q in qlist}
    for panel in ('gkbench-six-20261201/bench','gkbench-six-20261201/confirm','gkbench-first-conflict-20261202/match'):
        avoid.update(s for q in read(WORK/panel/'panel.json')['questions'] for s in q['seeds'])
    table=Path('/private/tmp/gkbench-p3-rules67/GakumasCLI/ro/master/tables/IdolCard.jsonl')
    idols={c['id']:c for line in table.read_text().splitlines() if (c:=json.loads(line)['decoded'])}
    groups=defaultdict(list)
    for q in qlist:
        if q['collection'] not in ('hif','idolroad','nia','hajime') or f[q['id']] in excluded:continue
        card=idols[read(CATALOG/'questions'/f"{q['id']}.json")['idol_card_id']]
        kind=card['examEffectType']['name'].removeprefix('PRODUCE_EXAM_EFFECT_TYPE_EXAM_')
        groups[kind].append({k:q[k] for k in ('id','collection','round','kind','plan','sha256')}|dict(specialty=kind,family=f[q['id']],idol=card['id']))
    picks=[];used=set()
    for kind,items in sorted(groups.items()):
        pools=Counter()
        for i in range(4):
            choices=[q for q in items if q['family'] not in used]
            q=min(choices,key=lambda q:(pools[q['collection']],digest('validated-v2-three-way/'+q['id'])))
            used.add(q['family']); pools[q['collection']]+=1
            q['seeds']=[1+int(digest(f"validated-v2-seals/{q['id']}/{s}")[:16],16)%(2**31-2) for s in range(4)]
            q['host']='mac' if i==0 else 'lan'
            picks.append(q)
    seeds=[s for q in picks for s in q['seeds']]
    assert len(picks)==len(used)==24 and len(set(seeds))==96 and not avoid.intersection(seeds)
    picks.sort(key=lambda q:digest('validated-v2-order/'+q['id']))
    write(HERE/'panel.json',dict(questions=picks,specialties=first['specialties'],excluded_families=sorted(excluded),threads=2,rules=67,wall_seconds_per_move=10,logical_limit_per_move=0,cutoff='16:08 HKT',endpoint='Independent exploratory confirmation for guarded: start challenger only if training and development selection both at least +1% geometric and no hard timeouts on the development selection. Target 24 x 4 paired practice deals. Use maximum complete slot prefix at cutoff. Require at least +2%, both family and nested two-sided 97.5% intervals above zero, no hard timeouts and stock replay. Mixed official collections; report actual counts.'))
    print(dict(Counter(q['collection'] for q in picks)), Counter(q['host'] for q in picks))
if __name__=='__main__':main()
