"""Correct the calibration exclusions without looking at outcomes. Preserve all clean rows."""
from collections import Counter
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'gkbench-p4-20261201/reveal/bench'))
from prepare import CATALOG,COLLECTIONS,digest,families,read,write

def main():
    d=HERE.parent; old=read(d/'calibrated-confirm/panel.json')['questions']
    beta_dev=set(read(d/'value/drift-design.json')['families']);train=set(read(d/'value/training.json')['train_families']);prev={q['family'] for q in read(d/'calibrated/panel.json')['questions']}
    assert len(beta_dev)==10 and len(train)==24 and len(prev)==35
    excluded=beta_dev|train|prev;pure={q['family'] for q in read(d/'bench/panel.json')['questions']};catalog=[q for q in read(CATALOG/'plan.json')['questions'] if q['kind']!='lesson'];mapping=families(catalog)
    keep=[q for q in old if q['family'] not in excluded];bad=[q for q in old if q['family'] in excluded];assert len(keep)==23 and {q['family'] for q in bad}=={'AS-ZAC8DF5R','AS-DDCRRSTM'}
    used={q['family'] for q in keep};plans=Counter(q['plan'] for q in keep);historical=set();seen_seeds={q['seed'] for q in catalog}
    for p in ROOT.glob('gkbench-*/**/panel.json'):
        if p==HERE/'panel.json':continue
        data=read(p)
        if not isinstance(data,dict):continue
        for tab in [data.get('questions',[])]+list(data.get('split',{}).values()):
            if not isinstance(tab,list):continue
            for q in tab:
                if not isinstance(q,dict):continue
                if q.get('id') in mapping and p!=d/'calibrated-confirm/panel.json':historical.add(mapping[q['id']])
                seen_seeds.update(q.get('seeds',[]));
                if 'seed' in q:seen_seeds.add(q['seed'])
    replacement={};counts=Counter(q['plan'] for q in keep if q['collection']=='hajime')
    for a in bad:
        candidates=[q for q in catalog if q['collection']==a['collection'] and mapping[q['id']] not in used|excluded]
        q=min(candidates,key=lambda q:(mapping[q['id']] in pure,counts[q['plan']],plans[q['plan']],mapping[q['id']] in historical,digest('calibrated-new-family-selection-v1/'+q['id'])))
        f=mapping[q['id']];used.add(f);counts[q['plan']]+=1;plans[q['plan']]+=1
        row={k:q[k] for k in ('id','round','plan','sha256','collection','kind')};row.update(family=f,older_targeted_family=f in historical,prior_primary_family=f in pure)
        row['seeds']=[int(digest(f'calibrated-new-family-natural-v1/{q["id"]}/{i}')[:16],16)%(2**31-2)+1 for i in range(4)]
        assert len(set(row['seeds']))==4 and not seen_seeds.intersection(row['seeds']);seen_seeds.update(row['seeds']);replacement[a['family']]=row
    questions=[replacement.get(q['family'],q).copy() for q in old]
    gates={read(d/'calibrated/gate.json')['development_family']}|{x['development_family'] for x in read(d/'calibrated/extra-gate.json')}
    for q in questions:q['calibrated_wiring_gate_exposure']=q['family'] in gates
    assert not ({q['family'] for q in questions}&excluded) and len({q['family'] for q in questions})==25 and len({s for q in questions for s in q['seeds']})==100
    result=dict(rules=67,slope=.12203969855314946,questions=questions,hard_excluded_families=sorted(excluded),value_fit=sorted(train),slope_fit=sorted(beta_dev),initial_calibration_trial=sorted(prev),prior_replaced={k:r['id'] for k,r in replacement.items()})
    path=HERE/'panel.json'
    if path.exists():assert read(path)==result
    else:write(path,result)
    print(result['prior_replaced'],sum(q['calibrated_wiring_gate_exposure'] for q in questions),sum(q['older_targeted_family'] for q in questions),sum(q['prior_primary_family'] for q in questions))
if __name__=='__main__':main()
