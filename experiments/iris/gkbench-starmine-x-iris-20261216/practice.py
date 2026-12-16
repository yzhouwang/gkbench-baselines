"""Private v67 practice on a separate panel. Does not contact the hosted service."""
import json, os, time, multiprocessing as mp, statistics, hashlib
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from gkbench.runner import play_episode
from gkbench.referee import Referee
from gkbench import algos
HERE=Path(__file__).resolve().parent
OUT=HERE/'practice'
MIX=HERE.parent/'gkbench-hif-mix-routed-20261214'
def read(p):
    return json.loads(p.read_bytes())
def init():
    global actor
    ordinal=(mp.current_process()._identity[0]-1)%16
    os.sched_setaffinity(0,{2*ordinal})
    actor=algos.make(str(HERE/'iris.py')+':Iris')
    actor.prepare()
def one(u):
    if (HERE/'hold-practice').exists():return False
    q=u['question']
    f=OUT/(q+'-'+str(u['slot'])+'.json')
    if f.exists():
        assert all(read(f)[k]==v for k,v in u.items())
        return True
    problem=dict(id=q,set='hif',family=u['family'],loadout=read(MIX/'questions'/(q+'.json')))
    seed=dict(index=u['slot'],seed=u['seed'],split='practice')
    t=time.perf_counter()
    cpu=time.process_time()
    ep=play_episode(problem,seed,actor,10.,keep_obs=False)
    elapsed=time.perf_counter()-t
    cpu=time.process_time()-cpu
    assert ep['final']['finished'] and not ep['err'],(q,ep['err'])
    steps=ep['steps']
    actions=[s['action'] for s in steps]
    ref=Referee(problem['loadout'],u['seed'])
    for action in actions:ref.step(tuple(action))
    assert ref.finished and ref.score==ep['final']['score']
    ev=actor.actor.phase.early.events
    row=dict(**u,**ep['final'],elapsed=elapsed,cpu=cpu,actions=actions,replayed=True,algo=actor.name,
             step_ms=[s['step_ms'] for s in steps],races=sum(bool(a.get('race')) for a in ev),
             accepted=sum(bool(a.get('pick')) and bool(a.get('race')) for a in ev),
             proposals=sum(bool(a.get('proposal')) for a in ev))
    tmp=f.with_suffix('.tmp')
    tmp.write_text(json.dumps(row,allow_nan=False)+'\n')
    tmp.replace(f)
    return True

def main():
    OUT.mkdir(exist_ok=True)
    panel=read(HERE/'panel.json')
    assert len(panel)==len(set(r['seed'] for r in panel))==960
    assert {(r['question'],r['slot']) for r in panel}=={(q,i) for q in read(HERE/'scope.json')['hif']['ids'] for i in range(8)}
    assert not (HERE/'hold-practice').exists()
    started=time.time()
    with ProcessPoolExecutor(16,mp_context=mp.get_context('spawn'),initializer=init) as p:
        jobs=[p.submit(one,u) for u in panel]
        for i,j in enumerate(as_completed(jobs),1):
            if not j.result():continue
            if i%40==0: print('finished',i,round(time.time()-started,1),flush=True)
    print('saved',len(list(OUT.glob('*.json'))),flush=True)
