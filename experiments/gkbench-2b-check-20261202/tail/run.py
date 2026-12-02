"""Replay private referee snapshots while showing the frozen model public inputs only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
sys.path[:0] = [str(ROOT/'gkbench-context-draw-20261202/tail'), str(OUT.parent)]
from common import HERE, read, write, restore, sha, source

def publichash(value):
    return hashlib.sha256(source.enc(value)).hexdigest()

def panel():
    jobs = [j for j in read(HERE/'manifest.json')['jobs'] if j['slot'] in (0,1)]
    return sorted(jobs, key=lambda j: (j['slot'], j['id']))

def state(job):
    path = HERE / 'states' / job['path']
    assert sha(path) == job['sha']
    return read(path)

def preflight():
    from types import SimpleNamespace
    sys.path.insert(0, str(ROOT/'gkbench-submission-20261115/algorithms'))
    from ghl_models import GHLV3
    old = GHLV3()
    result = []
    try:
        for j in panel():
            d = state(j)
            if j['slot'] or d['case']['plan'] != 'PLAN2':
                continue
            for side in ('a','b'):
                ref = restore(d['case'],d[side])
                try:
                    prompt = old.request(op='model_prompt', obs=ref.obs(), loadout=ref.loadout_public)
                    row = dict(ok=True, keys=len(prompt['options']), tokens_est=prompt['estimatedTotalTokens'], prompt=publichash(prompt))
                except (ValueError, RuntimeError) as exc:
                    row = dict(ok=False, error=str(exc))
                result.append(dict(id=j['id'],side=side,**row))
    finally:
        old.close()
    write(OUT/'original-bridge-logic.json', result)
    print(result)

decision_cache = {}

def rollout(j, side):
    from public_2b import choose, VERSION
    input_sha = sha(OUT.parent/'public_2b.py')
    assert read(OUT/'public-inputs.json')['prompt_sha']==input_sha
    d=state(j)
    ref=restore(d['case'],d[side])
    partial=OUT/'in_progress'/side/j['path']
    moves=[]
    if partial.exists():
        ledger=read(partial)
        assert ledger['prompt_sha']==input_sha and ledger['state_sha']==j['sha']
        for m in ledger['moves']:
            assert m['public']==publichash(ref.obs())
            ref.step(tuple(m['move']))
        moves=ledger['moves']
    while not ref.finished:
        o=ref.obs()
        actions=ref.legal()
        is_forced=len(actions)==1
        t,c=time.monotonic(),time.process_time()
        if is_forced:
            a, meta = actions[0], {}
        else:
            key = publichash([o,ref.loadout_public])
            if key in decision_cache:
                a, original_meta = decision_cache[key]
                meta = dict(original_meta, public_cache_hit=True)
            else:
                a, meta = choose(o,ref.loadout_public)
                assert meta.get('model')=='ckpt-v3-2b' and meta.get('fallback') is False and meta.get('prompt_version')==VERSION
                decision_cache[key] = a, meta
        a=tuple(a)
        assert a in actions
        moves.append(dict(public=publichash(o), move=a, forced=is_forced, wall=time.monotonic()-t,
                          client_cpu=time.process_time()-c,meta=meta))
        ref.step(a)
        write(partial,dict(prompt_sha=input_sha,state_sha=j['sha'],moves=moves))
    receipt=dict(id=j['id'],slot=j['slot'],state_sha=j['sha'],prompt_sha=input_sha,side=side,moves=moves,score=ref.score)
    write(OUT/'runs'/side/j['path'], receipt)

def stored(j,side):
    return (OUT/'runs'/side/j['path']).exists()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--original-bridge',action='store_true');p.add_argument('--slot',type=int);p.add_argument('--wave',type=int,choices=(1,2,3))
    args=p.parse_args()
    source.init()
    if args.original_bridge:return preflight()
    for j in panel():
        first={'AS-2JMM58RD','AS-43ZNEAEE','AS-BZW6C5KQ'}
        wave = 1 if j['slot']==0 and j['id'] in first else 2 if j['slot']==0 else 3
        if args.wave and wave!=args.wave:continue
        if args.slot is not None and j['slot']!=args.slot: continue
        for side in ('a','b'):
            if not stored(j,side):
                rollout(j,side)
                print(j['path'],side, flush=True)

if __name__=='__main__':main()
