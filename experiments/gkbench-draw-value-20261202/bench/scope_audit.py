"""Validate split identities and both arms' freeze records independently of score aggregation."""
import hashlib
import json
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
PREV=ROOT/'gkbench-information-penalty-20261202'
sys.path.insert(0,str(ROOT/'gkbench-p4-20261201/reveal/bench'))
from prepare import CATALOG,families

def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ids(rows, key):return {q[key] for q in rows}
def seeds(rows):return {s for q in rows for s in q['seeds']}

def main():
    labels=read(HERE.parent/'labels/manifest.json')['questions']
    qs=read(HERE/'panel.json')['questions']
    previous=[q for src in ['calibrated','calibrated-confirm-v2'] for q in read(PREV/src/'panel.json')['questions']]
    mapping=families([q for q in read(CATALOG/'plan.json')['questions'] if q['kind']!='lesson'])
    for rows in (labels,qs,previous):
        for q in rows:assert mapping[q['id']]==q['family']
    assert len(ids(qs,'family'))==len(qs)==31
    assert len(seeds(qs))==186
    assert not ids(qs,'family')&(ids(labels,'family')|ids(previous,'family'))
    assert not seeds(qs)&(seeds(labels)|seeds(previous))
    a,b=(read(HERE/f'{x}-freeze.json') for x in ('fan','draw'))
    shared=set(a)&set(b)
    assert all(a[k]==b[k] for k in shared)
    per={}
    for arm in ('fan','draw'):
        got=read(HERE/f'verified-{arm}.json')
        assert got['panel_sha']==sha(HERE/'panel.json')
        keys={ (r['id'],r['seed']) for r in got['verified'] }
        assert len(keys)==len(got['verified'])
        assert len(got['failed'])+len(got['verified'])==186
        per[arm]={'verified':len(keys),'moves':sum(r['moves'] for r in got['verified']),'freeze':sha(HERE/f'{arm}-freeze.json')}
    report={'panel':sha(HERE/'panel.json'),'label_manifest':sha(HERE.parent/'labels/manifest.json'),'draw_model':sha(HERE.parent/'model/draw-model.json'),
            'training_or_development_families':len(ids(labels,'family')),'old_formal_families':len(ids(previous,'family')),
            'families':len(qs),'unique_deals':len(seeds(qs)),'family_overlap':0,'seed_overlap':0,
            'known_old_drift_families':[q['family'] for q in qs if q['previous_unit_price_drift']],
            'older_targeted_families':sum(q['previous_targeted_panel'] for q in qs),'common_frozen_files_and_runtime_hashes':len(shared),'arms':per}
    (HERE/'scope-audit.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)

if __name__=='__main__':main()
