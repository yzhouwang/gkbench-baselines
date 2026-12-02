"""Freeze a family partition and natural-deal stream using catalog metadata only."""
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'gkbench-p4-20261201/reveal/bench'))
from prepare import families, CATALOG, COLLECTIONS, read
def h(s): return hashlib.sha256(s.encode()).hexdigest()

def main():
    old = ROOT / 'gkbench-information-penalty-20261202'
    values = old / 'value'
    base = set(read(values/'training.json')['train_families']) | set(read(values/'drift-design.json')['families'])
    reserved = {'AS-DDCRRSTM','AS-ZAC8DF5R'}
    options = [r for r in read(old/'calibrated/panel.json')['questions'] if r['collection']=='hajime']
    added = [r['family'] for r in sorted(options,key=lambda r:h('new-draw-train-hajime-v1/'+r['family']))[:3]]
    allowed = (base-reserved) | set(added)
    src=[q for q in read(CATALOG/'plan.json')['questions'] if q['kind']!='lesson']
    fmap=families(src)
    candidates=defaultdict(list)
    for q in src:
        if fmap[q['id']] in allowed: candidates[fmap[q['id']]].append(q)
    rows=[]
    for f,items in sorted(candidates.items()):
        q=min(items,key=lambda q:h('draw-q-v1/'+q['id']))
        rows.append({k:q[k] for k in ('id','collection','plan','round','sha256')} | dict(family=f))
    assert len(rows)==len(allowed)==35
    group=defaultdict(list)
    for q in rows: group[q['collection']].append(q)
    dev=set()
    for c in COLLECTIONS:
        choices=sorted(group[c],key=lambda q:h('draw-dev-v1/'+q['family']))
        n=max(1,round(len(choices)*.22))
        dev.update(q['family'] for q in choices[:n])
    for q in rows:
        q['split']='dev' if q['family'] in dev else 'fit'
        q['seeds']=[int(h(f"causal-draw-v1/{q['id']}/{i}")[:15],16)%(2**31-2)+1 for i in range(40)]
    assert not reserved & {q['family'] for q in rows} and len({i for q in rows for i in q['seeds']})==40*len(rows)
    doc=dict(rules=67, source_family_count=len(allowed), excluded=sorted(reserved),hajime_added=added,
             dev_families=sorted(dev), policy='UINet 2.1 public greedy, lowest legal index on ties',questions=rows)
    out=json.dumps(doc,sort_keys=True,indent=2)+'\n';target=HERE/'manifest.json'
    if target.exists():assert target.read_text()==out
    else:target.write_text(out)
    print(added,Counter(q['split'] for q in rows),Counter(q['collection'] for q in rows),h(out))
if __name__=='__main__':main()
