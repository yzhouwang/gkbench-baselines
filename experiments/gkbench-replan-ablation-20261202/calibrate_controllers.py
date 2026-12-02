"""Independent decision timings on the five previously studied development setup screens."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import random
import sys
import time

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
sys.path.insert(0,str(WORK/'gkbench-public-continuation-20261202/planner/setup'))
from setup_cases import restore, engine, install
from controllers import build_hint, choose, consume_hint, create_policy


def scrub(ref,domain):
    return ref.sample_world(random.Random(domain))


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--worlds',type=int,default=4)
    p.add_argument('--reversed',action='store_true',help='reverse each screen’s arm order in the second pass')
    args=p.parse_args()
    engine.setup()
    install()
    net=create_policy(threads=2)
    source=WORK/'gkbench-public-continuation-20261202/planner/setup/protocol.json'
    data=json.loads(source.read_bytes())['cases']
    rows=[]
    for i,case in enumerate(data):
        ref=restore(case)
        obs=ref.obs()
        cursor,prep=build_hint(obs,scrub(ref,'dev-root'),tuple(case['prep']),
                               policy=net,deadline=time.monotonic()+10.)
        prior=source.parent/'rows-new'/f"{case['id']}-{case['i']}.json"
        frozen=json.loads(prior.read_bytes())['frozen_plans']['prep_plan']
        parity=json.loads(json.dumps(asdict(cursor.plan)))==frozen
        assert parity, 'Frozen legacy option reconstruction drifted'
        ref.step(tuple(case['prep']))
        forced=[]
        while not ref.finished:
            obs=ref.obs()
            hint,record=consume_hint(cursor,obs)
            if len(obs['legal'])>1:break
            forced.append(record)
            ref.step(tuple(obs['legal'][0]))
        if ref.finished:
            rows.append(dict(q=case['id'],i=case['i'],prepare=prep,ended=True));continue
        result=choose(obs,scrub(ref,'dev-replan'),hint,worlds=args.worlds,policy=net,
                      order=('B','C') if (i%2==0) != args.reversed else ('C','B'))
        rows.append(dict(q=case['id'],i=case['i'],prepare=prep,forced=forced,hint=hint,hit=record,legacy_rules_exact=parity,**result))
        print(case['id'],[(arm,result['metrics'][arm]['completed_worlds'],round(result['metrics'][arm]['cpu'],3)) for arm in ('B','C')],flush=True)
    label='-reversed' if args.reversed else ''
    target=HERE/f'development-controllers-{args.worlds}w{label}.json'
    target.write_text(json.dumps(dict(worlds=args.worlds,rows=rows,
       controller_sha=hashlib.sha256((HERE/'controllers.py').read_bytes()).hexdigest()),indent=2)+'\n')

if __name__=='__main__':main()
