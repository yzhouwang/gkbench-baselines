"""Summarize independent-deck counterfactuals by family."""
import json
import math
import random
import statistics
from pathlib import Path

HERE=Path(__file__).resolve().parent
def paired_logs(pair):
    return [math.log((b+1.)/(a+1.)) for a,b in zip(*pair)]
def uncertainty(diffs):
    r=random.Random(37341)
    means=sorted(statistics.mean(r.choices(diffs,k=len(diffs))) for _ in range(10000))
    return [math.expm1(v) for v in (means[249],statistics.mean(diffs),means[9749])]
def main():
    rows=[]
    for d in sorted((HERE/'audit').iterdir()):
        r=[json.loads(x.read_bytes()) for x in sorted(d.glob('*.json'))]
        if len(r)!=4: continue
        greedy=paired_logs(r[0]['policy_scores'])
        fan=paired_logs(list(zip(*(v['fan_scores'] for v in r))))
        rows.append(dict(question=d.name,turn=r[0]['turn'],mean_uinet=statistics.mean(greedy),
                         mean_fan=statistics.mean(fan),validation_seconds=r[0]['wall_uinet'],
                         fan_scores=[v['fan_scores'] for v in r],uinet_scores=r[0]['policy_scores']))
    if not rows: return
    measured=[r['mean_fan'] for r in rows]
    accepted=[r['mean_uinet']>0. for r in rows]
    result=dict(states=len(rows),deals=4*len(rows),mean_specialty_unweighted=uncertainty(measured),
                accepted=sum(accepted),with_gate=uncertainty([x if gate else 0 for x,gate in zip(measured,accepted)]),
                agreement=sum((v>0)==a for v,a in zip(measured,accepted)),rows=rows)
    (HERE/'audit-summary.json').write_text(json.dumps(result,indent=2))
    print({k:v for k,v in result.items() if k!='rows'})
if __name__=='__main__':main()
