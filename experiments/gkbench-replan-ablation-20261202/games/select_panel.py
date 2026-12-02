"""Freeze the independent complete-game panel before terminal scores are opened."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'gkbench-p4-20261201/reveal/bench'))
from prepare import CATALOG,COLLECTIONS,digest,families,old_panels,read,write


def select():
    questions=[q for q in read(CATALOG/'plan.json')['questions'] if q['kind']!='lesson']
    family=families(questions)
    primary=read(HERE.parent/'panel.json')
    seen=set(primary['excluded_families'])|{q['family'] for q in primary['questions']}
    seen.update(family[i] for i in old_panels() if i in family)
    used_seeds={q['seed'] for q in questions}
    parts=[primary['questions']]
    paths=sorted(ROOT.glob('gkbench-*20261202/*/panel.json'))
    for file in paths:
        if file==HERE/'panel.json':continue
        panel=read(file);parts.append(panel.get('questions',panel.get('states',[])))
    historical=read(ROOT/'gkbench-p4-20261201/reveal/bench/panel.json')
    parts.extend(historical['split'].values())
    for cases in parts:
        for item in cases:
            if item.get('id') in family:seen.add(family[item['id']])
            used_seeds.update(item.get('seeds',[]))
            if 'seed' in item:used_seeds.add(item['seed'])
    selected=[];counts=Counter();chosen=set()
    for c in COLLECTIONS:
        local=set()
        for i in range(2):
            available=[q for q in questions if q['collection']==c and family[q['id']] not in seen|chosen]
            q=min(available,key=lambda q:(q['plan'] in local,counts[q['plan']],digest('natural-one-shot-v1/'+q['id'])))
            local.add(q['plan']);counts[q['plan']]+=1;chosen.add(family[q['id']])
            row={k:q[k] for k in ('id','kind','round','collection','plan','sha256')}
            row['family']=family[q['id']]
            row['seeds']=[1+int(digest('natural-fan-one-shot-v1/'+q['id']+'/'+str(s))[:16],16)%(2**31-2) for s in range(2)]
            assert not set(row['seeds'])&used_seeds
            used_seeds.update(row['seeds']);selected.append(row)
    assert len(chosen)==10
    return dict(questions=selected,wall_seconds_per_move=10,logical_limit_per_move=0,rules=67,
                threads=2,excluded_families=sorted(seen),score_contrasts=['B/F','C/F','B/C'])

if __name__=='__main__':
    write(HERE/'panel.json',select())
    print('panel',hashlib.sha256((HERE/'panel.json').read_bytes()).hexdigest())
