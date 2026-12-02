"""Freeze an all-specialty prospective test conditional on the twelve previously chosen HIF families."""
import hashlib
import json
from pathlib import Path

here = Path(__file__).resolve().parent
prior = here.parents[1] / 'gkbench-first-conflict-20261202'
old = [json.loads((prior / part / 'panel.json').read_bytes()) for part in ('match', 'confirm')]
doc = old[0]
used = {s for d in old for q in d['questions'] for s in q['seeds']}
namespace = 'gkbench/rules67/public-continuation/multistep-heldout/v1'
for q in doc['questions']:
    seeds = [1 + int.from_bytes(hashlib.sha256(f"{namespace}/{q['id']}/{i}".encode()).digest()[:8], 'big') % (2**31-2) for i in range(4)]
    assert len(set(seeds)) == 4 and not used.intersection(seeds)
    used.update(seeds)
    q['seeds'] = seeds
assert len({q['family'] for q in doc['questions']}) == 12
doc.update(arms=['old','new','old_plan','new_plan','fan'], slots=4, seed_namespace=namespace,
    selection='All 12 HIF families in prior first-conflict panel, six specialties equally represented. These families must be excluded from learning and tuning. All four seeds per question are new.',
    endpoint='Primary geometric ratio new_plan / published FanBudget on all positive matched pairs. Secondary new_plan/old_plan, new/old, old_plan/old and new_plan/new. Two-sided 95% percentile intervals, 20k resamples stratified by specialty and clustered by family, plus nested family/paired-seed interval. Arithmetic means, W/T/L, cutoffs, cumulative CPU, chronological end-to-end decision latency, and condition-branch metrics reported separately. Scores from earlier panels are not pooled.',
    computational_budget='Every decision must return inside 10s, maximum two native threads, one CPU thread for the small public-policy network. Root strategies use only public observations/scrubbed worlds. Full trajectory replay on stock rules 67.',
    assignment='Each matched 5-arm group entirely on one host. Mac even / Linux LAN odd question indices; if LAN is unavailable before launch all five arms for its questions run together on Mac instead. Disclose actual host. 4 complete seeds per family; if deadline 15:22 HKT approaches, the predeclared minimum first 2 slots in ALL families, separately label runtime and coverage limitations.',
    freeze_time='2026-12-02 14:24 HKT, before any prospective matches or fitted weights.')
target = here / 'panel.json'
payload = json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=2)+'\n'
if target.exists():
    assert target.read_text() == payload
else:
    target.write_text(payload)
print(hashlib.sha256(payload.encode()).hexdigest())
