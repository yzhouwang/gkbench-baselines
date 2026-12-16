"""Practice-only guard regression. No access to hidden evaluation sessions."""
from hosted import HERE,QUESTIONS,sdk,read,play_episode,OUT
from iris_checked import Iris
import sys
from collections import Counter
actor=Iris()
actor.prepare()
seed=int(sys.argv[1])
def run(q,seed,k):
    ep=play_episode(dict(id=q,set=k,family=q,loadout=read(QUESTIONS/(q+'.json'))),
                  dict(index=0,seed=seed,split='practice'),actor,10,keep_obs=False)
    ev=actor.actor.phase.early.events
    rejected=[e for e in ev if e.get('incomplete_veto')]
    assert all(e['proposal']>0 and not e['first_full'] and e['pick']==0 for e in rejected)
    r=dict(q=q,seed=seed,actions=len(ep['steps']),score=ep['final']['score'],maxms=max(s['step_ms'] for s in ep['steps']),vetoes=len(rejected),incumbents=actor.wl2_recoveries,finished=ep['final']['finished'],err=ep['err'])
    print(r,flush=True)
    return r
if seed==0:
    rows=[]
    for ref in read(OUT/'practice.json')['results']:
        r=run(ref['q'],19261216,ref['collection'])
        assert r['incumbents']==0 and r['vetoes']==0 and r['finished'] and not r['err'] and r['actions']==ref['actions'] and r['score']==ref['score']
        rows.append(r)
    sdk.save_json(HERE/'regression2.json',rows)
else:
    r=run('AS-FQ4W53WN',seed,'idolroad')
    assert r['finished'] and not r['err'] and (r['incumbents'] or r['vetoes'])
    sdk.save_json(HERE/f'checked2-{seed}.json',r)
