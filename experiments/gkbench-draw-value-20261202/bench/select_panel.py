"""Blind rules-67 exam selection using connected card/deck families."""
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0,str(ROOT/'gkbench-p4-20261201/reveal/bench'))
from prepare import CATALOG, COLLECTIONS, digest, families, read, write

def main():
    previous = ROOT / 'gkbench-information-penalty-20261202'
    card_fit = set(read(previous/'value/training.json')['train_families'])
    old_dev = set(read(previous/'value/drift-design.json')['families'])
    reserved = {'AS-DDCRRSTM', 'AS-ZAC8DF5R'}
    earlier = {q['family'] for name in ['calibrated','calibrated-confirm-v2'] for q in read(previous/name/'panel.json')['questions']}
    assert reserved <= old_dev and not reserved.intersection(card_fit | earlier)
    excluded = card_fit | (old_dev - reserved) | earlier
    catalog = [q for q in read(CATALOG/'plan.json')['questions'] if q['kind'] != 'lesson']
    mapping = families(catalog)
    history = set()
    prior_seeds = {q['seed'] for q in catalog}
    for path in ROOT.glob('gkbench-*/**/panel.json'):
        if path == HERE/'panel.json':
            continue
        panel = read(path)
        if not isinstance(panel, dict):
            continue
        for tab in [panel.get('questions', [])] + list(panel.get('split', {}).values()):
            if isinstance(tab, list):
                for q in tab:
                    if isinstance(q, dict):
                        if q.get('id') in mapping:
                            history.add(mapping[q['id']])
                        prior_seeds.update(q.get('seeds', []))
                        if 'seed' in q:
                            prior_seeds.add(q['seed'])
    used = set()
    result = []
    plans = Counter()
    for col in COLLECTIONS:
        count = 3 if col == 'hajime' else 7
        local = Counter()
        for _ in range(count):
            candidates = [q for q in catalog if q['collection'] == col and mapping[q['id']] not in used | excluded]
            q = min(candidates, key=lambda x: (mapping[x['id']] in history,local[x['plan']],plans[x['plan']],digest('draw-family-v1/'+x['id'])))
            family = mapping[q['id']]
            used.add(family)
            local[q['plan']] += 1
            plans[q['plan']] += 1
            row = {k:q[k] for k in ('id','collection','kind','round','plan','sha256')}
            seeds = [1 + int(digest(f'draw-cost-20261202-v1/{q["id"]}/{j}')[:16],16) % (2**31-2) for j in range(6)]
            assert len(set(seeds)) == 6 and not prior_seeds.intersection(seeds)
            prior_seeds.update(seeds)
            row.update(family=family,previous_targeted_panel=family in history,previous_unit_price_drift=family in old_dev,seeds=seeds)
            result.append(row)
    assert len(result) == len(used) == 31 and len(plans)==3 and not used.intersection(excluded)
    assert {q['family'] for q in result if q['collection']=='hajime'}==reserved|{'AS-KAS533NW'}
    write(HERE/'panel.json',dict(questions=result,rules=67,wall_seconds_per_move=10.,logical_limit_per_move=0,excluded_families=sorted(excluded),previous_drift_reserved=sorted(reserved)))
    print('questions',len(used),'seeds',sum(len(q['seeds']) for q in result),'plans',plans)

if __name__=='__main__':main()
