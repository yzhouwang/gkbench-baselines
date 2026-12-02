"""Score and replay the fixed primary training comparisons, on the stock kernel."""
from collections import Counter, defaultdict
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import random
from statistics import fmean, median
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'gkbench-p3-full-20261201'))

def percentile(values, fraction):
    i=(len(values)-1)*fraction
    low=math.floor(i)
    return values[low]+(values[math.ceil(i)]-values[low])*(i-low)

def aggregate(arm):
    from gkbench import engine
    engine.setup()
    from npc_runtime import install
    install()
    from gkbench.referee import Referee
    reads=sorted((HERE/arm).glob('*/*.json'))
    groups=defaultdict(list)
    results=[]
    subset=Counter()
    cpu=[]
    wall=[]
    finished=[]
    for p in reads:
        d=json.loads(p.read_bytes())
        qid=d['qid']
        spec=json.loads((ROOT/'gkbench-p3-full-20261201/questions'/f'{qid}.json').read_bytes())
        ref=Referee(spec,d['seed'])
        for a in d['moves']:
            ref.step(tuple(a))
        if not ref.finished or d['score']!=ref.score:
            raise ValueError((ref.score,d['score'],p))
        finished.append((qid,d['slot']))
        groups[qid].append(math.log(d['score']/d['baseline']))
        results.append(d)
        prior=ROOT/'gkbench-six-20261201/headroom/receipts/primary/wall/A-fan_budget'/qid/f"{d['slot']}.json"
        reference=json.loads(prior.read_bytes())
        for m in reference['moves'][d['shared_prefix']:]:
            cpu.append(m['seconds'])
        for m in d['suffix']:
            wall.append(m['seconds'])
            subset['eligible']+=int(bool(m.get('endgame') or m.get('validated')))
            subset['changed']+=int(bool(m.get('endgame_changed') or m.get('valid_changed')))
            subset['tree_solved']+=int(m.get('solved_worlds',0)>0)
            subset['discovery_completed']+=int('discovery_proposal' in m)
            subset['discovery_alt']+=int('discovery_proposal' in m and m['discovery_proposal']!=m['fan_action'])
            subset['public_checks']+=int('public_gain' in m)
            subset['public_timeouts']+=int(bool(m.get('validation_cutoff')))
            subset['over_10s']+=int(m['seconds']>10)
    rng=random.Random(72511)
    block=list(groups.values())
    estimates=[]
    for _ in range(10000):
        bs=rng.choices(block,k=len(block))
        pairs=[x for scores in bs for x in rng.choices(scores,k=len(scores))]
        estimates.append(100*math.expm1(fmean(pairs)))
    estimates.sort()
    return dict(pairs=len(results),families=len(groups),stock_replays=len(finished),
                geo_pct=100*math.expm1(fmean(x for l in groups.values() for x in l)),
                resample_95_pct=[percentile(estimates,x) for x in (.025,.975)],
                win=sum(x['score']>x['baseline'] for x in results),loss=sum(x['score']<x['baseline'] for x in results),
                tie=sum(x['score']==x['baseline'] for x in results),avg_score=fmean(x['score'] for x in results),
                avg_baseline=fmean(x['baseline'] for x in results),suffix_seconds=dict(median=median(wall),max=max(wall),
                         total=sum(wall),prior_historical_sum=sum(cpu)),mechanism=dict(subset))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('arms',nargs='+')
    args=parser.parse_args()
    if 'memo' in os.environ['GKMSCLIGPU_LIB']:
        raise RuntimeError('Use the stock library for independent replay')
    panel=json.loads((ROOT/'gkbench-six-20261201/bench/panel.json').read_bytes())['questions']
    assert len({q['family'] for q in panel})==len(panel)
    out={arm:aggregate(arm) for arm in args.arms}
    print(json.dumps(out,indent=2))
    (HERE/'report.json').write_text(json.dumps(out,indent=2)+'\n')
