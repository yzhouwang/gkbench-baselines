from common import *
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import multiprocessing as mp
import os
import random
import time

def public_check(ref):
    from gkbench.worlds import sample_world, export_world, import_world
    from ghl_p3 import canonical_world,decision_seed
    public=ref.obs(); b=ref.battle
    shadow=b.clone()
    shadow.session.edit(lambda view: view.deck.deck.reverse())
    shadow.session.deck.rng.state=0xa270822
    assert obs(shadow)==public
    outputs=[]
    seed=decision_seed(public)
    for alternate in (b,shadow):
        w=sample_world(alternate.session,random.Random(seed))
        assert w.deck.rng.state!=alternate.session.deck.rng.state
        assert w._loadout['seed']!=ref.battle.loadout['seed']
        # The exact stock serialization roundtrip used by the isolated search process.
        imported=import_world(export_world(w))
        assert sorted(imported.legal_actions())==sorted(ref.legal())
        before=alternate.clone();before.session=imported
        assert obs(before)==public
        canonical_world(imported,seed)
        outputs.append(bytes(imported._export()))
    assert outputs[0]==outputs[1]

def game(c,d,side,method):
    ref=restore(c,d[side]);b=ref.battle
    assert ref.obs()==obs(b)
    controller=None
    if method=='fan':
        public_check(ref)
        previous.runner.scorer=previous.scorer
        controller=previous.runner.IsolatedPolicy('fan',2)
        controller.start()
    trace=[]
    try:
        while not ref.finished:
            o=ref.obs()
            if controller is None:
                tic=time.process_time();twall=time.monotonic()
                pub,action=source.policy(b)
                assert pub==o
                dt=time.process_time()-tic
                wall=time.monotonic()-twall
                stats={}
            else:
                # Paired arms receive the same exogenous scrub stream for the same public
                # decision index. The policy RNG in the worker is keyed solely by screen.
                action,stats,wall=controller.decide(ref,o,{'id':c['id'],'seed':'public-tail-v1'},ref.decisions,10.,0)
                dt=stats.get('policy_cpu_seconds',0.)
            assert action in ref.legal()
            trace.append(dict(move=action,public=source.digest(source.enc(o)),cpu=dt,wall=wall,
                              forced=len(o['legal'])==1,hard=bool(stats.get('hard_timeout')),
                              cutoff=bool(stats.get('cutoff'))))
            ref.step(action)
    finally:
        if controller is not None: controller.close()
    return dict(score=ref.score,moves=trace)

def run(job):
    source.init()
    p=HERE/'states'/job['path']; assert sha(p)==job['sha']
    d=read(p);c=d['case']
    for method in ('fan','uinet') if job['slot']%2 else ('uinet','fan'):
        for side in ('b','a') if job['slot']%2 else ('a','b'):
            dst=HERE/'receipts'/method/side/job['path']
            if not dst.exists():
                result=game(c,d,side,method)
                write(dst,dict(method=method,side=side,state_sha=job['sha'],id=c['id'],slot=d['slot'],**result))
    return (job['id'],job['slot'])

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--workers',type=int,default=2);ap.add_argument('--limit',type=int);args=ap.parse_args()
    data=read(HERE/'manifest.json')
    assert data['design']==sha(HERE/'design.md')
    jobs=sorted(data['jobs'],key=lambda x:(x['slot'],x['id']))
    if args.limit:jobs=jobs[:args.limit]
    with ProcessPoolExecutor(args.workers,mp_context=mp.get_context('spawn')) as p:
        for f in as_completed([p.submit(run,j) for j in jobs]):
            print(*f.result(),flush=True)
if __name__=='__main__':main()
