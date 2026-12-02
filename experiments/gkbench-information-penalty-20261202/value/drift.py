"""Audit the native recycle hook while an executable public policy plays natural deals."""
import ctypes as C
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import hashlib,json,os,random,sys,time
from pathlib import Path
import numpy as np
from card_value import HERE,scale,weights

ROOT=HERE.parents[1]
sys.path[:0]=[str(HERE.parent/'native'),str(ROOT/'gkbench-p3-full-20261201'),str(ROOT/'gkbench-baselines-release/algorithms')]
from penalty_native import bind,dense_weights

def read(p):return json.loads(p.read_bytes())
def hd(s):return hashlib.sha256(s.encode()).hexdigest()

@lru_cache(maxsize=1)
def init():
    from gkbench import engine
    engine.setup()
    from npc_runtime import install
    install()
    from ghl_uinet_prior import PublicPolicy
    return PublicPolicy(threads=1)

def one(job):
    from gkbench.referee import Referee
    q,method,seed=job
    net=init()
    ref=Referee(read(ROOT/'gkbench-p3-full-20261201/questions'/f"{q['id']}.json"),seed)
    roll=random.Random(hd(f'public-random-policy/{seed}'))
    scale0=scale(ref.obs())
    out=dict(family=q['family'],id=q['id'],seed=seed,policy=method,scale0=scale0,unit=0.,raw=0.,events=0,decisions=0,
             play=[0,0.],end=[0,0.],drink=[0,0.],early=[0,0.],late=[0,0.],moves=[])
    world=ref.battle.session;lib=bind(world._lib);dense=dense_weights(world,weights())
    while not ref.finished:
        obs=ref.obs();legal=list(map(tuple,obs['legal']))
        if len(legal)==1:a=legal[0]
        elif method=='public_random':a=roll.choice(legal)
        else:
            s=net.probabilities(obs);a=legal[max(range(len(s)),key=s.__getitem__)]
        pts=scale(obs);num=C.c_int();charge=C.c_double()
        # The public action is sealed before installing the evaluator-only hook.
        lib.gk_info_begin(world._core,dense,len(dense),pts)
        try:
            ref.step(a)
            lib.gk_info_state(world._core,C.byref(charge),C.byref(num))
        finally:lib.gk_info_clear()
        unit=charge.value/pts
        out['decisions']+=1;out['raw']+=charge.value;out['unit']+=unit;out['events']+=num.value
        out['moves'].append(list(a))
        for stratum in (a[0],'early' if obs['exam']['turn']<=obs['exam']['limit']/2 else 'late'):
            out[stratum][0]+=num.value;out[stratum][1]+=unit
    out['score']=ref.score
    return out

def safe_one(job):
    try:return one(job)
    except Exception as e:
        q,m,seed=job
        return dict(family=q['family'],id=q['id'],seed=seed,policy=m,error=type(e).__name__+': '+str(e))

def main():
    seed_panel=ROOT/'gkbench-replan-ablation-20261202/panel.json'
    formal={q['family'] for q in read(HERE.parent/'bench/panel.json')['questions']}
    train=set(read(HERE/'training.json')['train_families'])
    history=read(seed_panel)['questions']; blocked=formal|train;group=collections_by(history)
    qs=[]
    for collection in sorted(group):
        choices=sorted([q for q in group[collection] if q['family'] not in blocked],key=lambda q:hd('drift-panel-v1/'+q['family']))
        qs+=choices[:2]
    assert len(qs)==10 and len({q['family'] for q in qs})==10
    jobs=[(q,method,int(hd('drift-practice-v1/'+q['id']+'/'+str(j))[:7],16)) for q in qs for j in range(12) for method in ('uinet','public_random')]
    design=dict(source=str(seed_panel.relative_to(ROOT)),excluded=sorted(blocked),families=[q['family'] for q in qs],policies=['uinet','public_random'],deals_per_family=12,
                rule='All completed trajectories retained, even when no priced events. Real scores replayed in separate stock process. Net policy sees public observation only.')
    path=HERE/'drift-design.json'
    if path.exists():assert read(path)==design
    else:path.write_text(json.dumps(design,indent=2)+'\n')
    out=HERE/'drift-games.jsonl'
    done={}
    if out.exists():
        for line in out.read_text().splitlines():
            row=json.loads(line);done[row['id'],row['policy'],row['seed']]=row
    todo=[job for job in jobs if (job[0]['id'],job[1],job[2]) not in done]
    with ProcessPoolExecutor(2) as pool,out.open('a') as log:
        for row in pool.map(safe_one,todo):
            log.write(json.dumps(row,separators=(',',':'))+'\n');log.flush()
    print('Finished',len(jobs),flush=True)

def collections_by(qs):
    out={}
    for q in qs:out.setdefault(q['collection'],[]).append(q)
    return out

if __name__=='__main__':main()
