"""Freeze a new independently seeded replication on the same training-disjoint questions."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
read = lambda path: json.loads(path.read_bytes())
old = ROOT / 'gkbench-draw-value-20261202'
panel = read(old/'bench/panel.json')
known = {s for q in read(old/'labels/manifest.json')['questions'] for s in q['seeds']}
for path in ROOT.glob('gkbench-*/**/panel.json'):
    if path.parent == HERE:
        continue
    obj = read(path)
    if not isinstance(obj,dict):
        continue
    for group in [obj.get('questions',[])] + list(obj.get('split',{}).values()):
        if not isinstance(group,list):
            continue
        for q in group:
            if isinstance(q,dict):
                known.update(q.get('seeds',[]))
                if 'seed' in q:
                    known.add(q['seed'])
for q in panel['questions']:
    q['seeds'] = [1 + int.from_bytes(hashlib.sha256(f"conditional-draw-public-20261202-v2/{q['id']}/{s}".encode()).digest()[:8],'big') % (2**31-2) for s in range(6)]
    assert not known.intersection(q['seeds']) and len(set(q['seeds']))==6
    known.update(q['seeds'])
dest=HERE/'panel.json'
out=(json.dumps(panel,ensure_ascii=False,indent=2)+'\n').encode()
if dest.exists():
    assert dest.read_bytes()==out
else:
    dest.write_bytes(out)
print(hashlib.sha256(out).hexdigest())
