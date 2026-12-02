"""Whole-game paired estimates and family-cluster bootstrap for the one-change diagnostic."""
import json
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path

HERE=Path(__file__).resolve().parent
def main():
    panel=json.loads((HERE/'holdseed-panel.json').read_bytes())['questions']
    by=defaultdict(list); receipts=[]; pairs=[]
    for q in panel:
        for slot in range(2):
            paths=[HERE/'holdseed/wall'/arm/q['id']/f'{slot}.json' for arm in ['fan','once']]
            if not all(x.is_file() for x in paths):continue
            fan,new=[json.loads(x.read_bytes()) for x in paths]
            assert fan['seed']==new['seed']==q['seeds'][slot]
            assert fan['replay_verified'] and new['replay_verified']
            changes=sum(m['metrics'].get('proposer_changed',0) for m in new['moves'])
            assert 0<=changes<=1
            s,t=fan['score'],new['score']
            by[q['family']].append(math.log(t/s) if min(s,t)>0 else None)
            pairs.append(dict(question=q['id'],slot=slot,seed=fan['seed'],baseline=s,candidate=t,changes=changes))
            receipts.append((fan,new))
    valid=[statistics.mean(x for x in g if x is not None) for g in by.values() if any(x is not None for x in g)]
    rng=random.Random(240143); opts=sorted(statistics.mean(rng.choices(valid,k=len(valid))) for _ in range(10000))
    w=sum(p['candidate']>p['baseline'] for p in pairs); t=sum(p['candidate']==p['baseline'] for p in pairs)
    stats=[]
    for group in zip(*receipts):
        moves=[m for r in group for m in r['moves']]
        stats.append(dict(cpu=sum(m['metrics'].get('policy_cpu_seconds',0) for m in moves),
                          wall=sum(m['seconds'] for m in moves),steps=len(moves),
                          hard_timeouts=sum(bool(m['metrics'].get('hard_timeout')) for m in moves),
                          cutoffs=sum(bool(m['metrics'].get('cutoff')) for m in moves)))
    result=dict(pairs=len(pairs),families=len(by),relative=math.expm1(statistics.mean(valid)),
                family_interval=[math.expm1(opts[249]),math.expm1(opts[9749])],
                win_tie_loss=[w,t,len(by)*2-w-t if len(pairs)==48 else len(pairs)-w-t],
                nonpositive=sum(min(p['candidate'],p['baseline'])<=0 for p in pairs),
                changed=sum(p['changes'] for p in pairs),runtime=stats,rows=pairs)
    (HERE/'holdseed-results.json').write_text(json.dumps(result,indent=2))
    print({k:v for k,v in result.items() if k!='rows'})
if __name__=='__main__':main()
