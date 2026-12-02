"""Blind family/seed selection; only catalog and prior panel metadata are read."""
from collections import Counter
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'gkbench-p4-20261201/reveal/bench'))
from prepare import CATALOG,COLLECTIONS,digest,families,read,write

def main():
    catalog=[q for q in read(CATALOG/'plan.json')['questions'] if q['kind']!='lesson'];mapping=families(catalog)
    dev=read(ROOT/'gkbench-replan-ablation-20261202/games/panel.json')['questions']
    prev=read(HERE.parent/'calibrated/panel.json')['questions'];pure=read(HERE.parent/'bench/panel.json')['questions']
    excluded=set(read(HERE.parent/'value/training.json')['train_families'])|{q['family'] for q in [*dev,*prev]}
    earlier={q['family'] for q in pure};historic=set();seeds={q['seed'] for q in catalog}
    for p in ROOT.glob('gkbench-*/**/panel.json'):
        if p==HERE/'panel.json':continue
        d=read(p)
        if not isinstance(d,dict):continue
        for tab in [d.get('questions',[])]+list(d.get('split',{}).values()):
            if not isinstance(tab,list):continue
            for q in tab:
                if isinstance(q,dict):
                    if q.get('id') in mapping:historic.add(mapping[q['id']]);seeds.update(q.get('seeds',[]))
                    if 'seed' in q:seeds.add(q['seed'])
    used=set();selected=[];plans=Counter();capacity={}
    for c in COLLECTIONS:capacity[c]=len({mapping[q['id']] for q in catalog if q['collection']==c and mapping[q['id']] not in excluded})
    for c in sorted(COLLECTIONS,key=capacity.get):
        counts=Counter()
        for i in range(5):
            eligible=[q for q in catalog if q['collection']==c and mapping[q['id']] not in excluded|used]
            assert eligible
            q=min(eligible,key=lambda q:(mapping[q['id']] in earlier,counts[q['plan']],plans[q['plan']],mapping[q['id']] in historic,digest('calibrated-new-family-selection-v1/'+q['id'])))
            f=mapping[q['id']];used.add(f);counts[q['plan']]+=1;plans[q['plan']]+=1
            entry={k:q[k] for k in ('id','round','plan','sha256','collection','kind')};entry.update(family=f,older_targeted_family=f in historic,prior_primary_family=f in earlier)
            entry['seeds']=[int(digest(f'calibrated-new-family-natural-v1/{q["id"]}/{s}')[:16],16)%(2**31-2)+1 for s in range(4)]
            assert len(set(entry['seeds']))==4 and not seeds.intersection(entry['seeds']);seeds.update(entry['seeds']);selected.append(entry)
    assert len(used)==25 and not used.intersection(excluded) and len(plans)==3
    result=dict(rules=67,slope=.12203969855314946,questions=sorted(selected,key=lambda q:COLLECTIONS.index(q['collection'])),excluded_families=sorted(excluded),capacity=capacity)
    p=HERE/'panel.json'
    if p.exists():assert read(p)==result
    else:write(p,result)
    print('families',len(used),'prior main',len(used&earlier),'historical',len(used&historic),'plans',plans,'capacity',capacity)
if __name__=='__main__':main()
