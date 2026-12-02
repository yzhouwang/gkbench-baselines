"""Select independent families from metadata; exclude all alias families used for learning."""
from collections import Counter
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'gkbench-p4-20261201/reveal/bench'))
from prepare import CATALOG,COLLECTIONS,digest,families,read,write

def main():
    src=[q for q in read(CATALOG/'plan.json')['questions'] if q['kind']!='lesson']
    fmap=families(src)
    prior=read(HERE.parent/'bench/panel.json')
    preceding=read(HERE.parent/'fanbench/panel.json')
    tr=read(HERE.parent/'value/training.json')
    hard=set(tr['train_families'])|{q['family'] for q in prior['questions']}|set(prior['hard_excluded_families'])
    hard.update(q['family'] for q in preceding['questions'])
    history=set(prior['older_panel_families'])
    seeds={q['seed'] for q in src}
    for p in ROOT.glob('gkbench-*/**/panel.json'):
        if p==HERE/'panel.json':continue
        d=read(p)
        if not isinstance(d,dict):continue
        for tab in [d.get('questions',[])]+list(d.get('split',{}).values()):
            if isinstance(tab,list):
                for q in tab:
                    if isinstance(q,dict):seeds.update(q.get('seeds',[]))
    # Choose least abundant collection first to avoid spending families with narrow memberships.
    groups=sorted(COLLECTIONS,key=lambda c:len({fmap[q['id']] for q in src if q['collection']==c and fmap[q['id']] not in hard}))
    for count in (3,2):
        used=set();chosen=[];plans=Counter()
        for c in groups:
            local=Counter();rounds=Counter()
            for j in range(count):
                policy=[q for q in src if q['collection']==c and fmap[q['id']] not in hard|used]
                if not policy:break
                q=min(policy,key=lambda q:(fmap[q['id']] in history,local[q['plan']],plans[q['plan']],rounds[q['round']],digest('fan-replica-panel-v1/'+q['id'])))
                fam=fmap[q['id']];chosen.append({k:q[k] for k in ('collection','id','kind','plan','round','sha256')}|dict(family=fam,older_targeted_family=fam in history))
                used.add(fam);plans[q['plan']]+=1;local[q['plan']]+=1;rounds[q['round']]+=1
        if len(chosen)==len(COLLECTIONS)*count:break
    assert len(plans)==3 and len(chosen)==len(COLLECTIONS)*count and not used&hard
    for q in chosen:
        q['seeds']=[int(digest('fan-replica-natural-v1/'+q['id']+'/'+str(s))[:15],16)%(2**31-2)+1 for s in range(3)]
        assert len(set(q['seeds']))==3 and not seeds.intersection(q['seeds']);seeds.update(q['seeds'])
    ordered=sorted(chosen,key=lambda q:COLLECTIONS.index(q['collection']))
    out=dict(questions=ordered,hard_excluded=sorted(hard),families_per_collection=count,seeds_per_family=3,rules=67,
             source='Metadata only; older targeted panel exposures flagged; original archive, primary, both recent replanning panels excluded.')
    path=HERE/'panel.json'
    if path.exists():assert read(path)==out
    else:write(path,out)
    print(count,len(ordered),plans)
if __name__=='__main__':main()
