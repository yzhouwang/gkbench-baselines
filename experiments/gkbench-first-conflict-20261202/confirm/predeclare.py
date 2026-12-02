"""Freeze confirmatory seeds and contrasts after the first panel, before obtaining new scores."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = HERE.parent/'match/panel.json'
assert hashlib.sha256(src.read_bytes()).hexdigest() == '842eb60479bcdb7f3615b78e59f166772237af40b67bc857f50d4347d1db2a35'
doc = json.loads(src.read_bytes())
namespace = 'gkbench/r67/first-conflict/confirm-fresh-3arm/v1'
oldseeds = {s for q in doc['questions'] for s in q['seeds']}
seen = set()
for q in doc['questions']:
    seeds = [1+int.from_bytes(hashlib.sha256(f"{namespace}/{q['id']}/{i}".encode()).digest()[:8],'big')%(2**31-2) for i in range(4)]
    assert not (set(seeds) & (oldseeds | seen)) and len(set(seeds)) == 4
    seen.update(seeds)
    q['seeds'] = seeds

doc.update(selection='The same 12 HIF question families as the first panel; four new independently namespace-derived seeds for each.',
           seed_namespace=namespace,arms=['base','first','base12'],
           endpoint='Primary first/base12, secondary first/base. Positive paired geometric GKBench score ratio over all 48 complete triples. Report arithmetic means, W/T/L, deadline events, CPU, real expansions and wall time. Stratified family bootstrap preserving all paired seeds then a two-level family/deal bootstrap. 20,000 replicates; bootstrap seed 20261202.',
           budget='base/first request 10000 transitions per measured native proposal; base12 requests 12000, calibrated to the prior panel only. This approximates comparable work. Report actual realized costs.',
           timing='Two native threads and 10s per decision. Each triple on one machine. Even question indices Mac, odd workstation, in the order inherited from the first panel. Rotate arm order by question and slot.',
           deadline='2026-12-02 14:36 HKT. If all 48 triples cannot finish, report slots 0 and 1 only when complete for all 12 families; partial cases are printed only as progress.')
dest=HERE/'panel.json'
payload=json.dumps(doc,ensure_ascii=False,sort_keys=True,indent=2)+'\n'
if dest.exists():
    assert dest.read_text()==payload
else:
    dest.write_text(payload)
print(hashlib.sha256(dest.read_bytes()).hexdigest())
