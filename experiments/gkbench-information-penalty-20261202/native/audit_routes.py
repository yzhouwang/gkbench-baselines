"""Verify selected raw score and native innovation for searched routes and the old winner replay."""
import ctypes as C
import hashlib
import json
from pathlib import Path
import random
import sys
from collections import Counter

HERE=Path(__file__).resolve().parent
STUDY=HERE.parent
ROOT=STUDY.parent
sys.path[:0]=[str(STUDY),str(STUDY/'value'),str(ROOT/'gkbench-baselines-release/algorithms'),str(ROOT/'gkbench-p3-full-20261201')]
from card_value import weights,scale
from calibrate import read,scenarios
from gkbench import engine
from gkbench.referee import Referee
from npc_runtime import install
from penalty_native import Prepared,bind,dense_weights


def replay(sess,forced,path,unit):
    world=sess.clone()
    lib=bind(world._lib);table=dense_weights(world,weights())
    lib.gk_info_begin(world._core,table,len(table),unit)
    penalty,n=C.c_double(),C.c_int()
    try:
        for a in [forced,*path]:
            assert tuple(a) in world.legal_actions()
            world.step(tuple(a),observe=False)
        assert world.finished
        lib.gk_info_state(world._core,C.byref(penalty),C.byref(n))
        return int(world.state.score),penalty.value,n.value
    finally:
        lib.gk_info_clear()


def main():
    engine.setup();install()
    rows=[]
    for ord,(q,receipt,idx) in enumerate(scenarios()):
        cfg=read(ROOT/'gkbench-p3-full-20261201/questions'/f"{q['id']}.json")
        ref=Referee(cfg,receipt['seed'])
        for m in receipt['moves'][:idx]:ref.step(tuple(m['action']))
        obs=ref.obs();unit=scale(obs)
        world=ref.sample_world(random.Random(f"info-route-audit/{q['id']}/{idx}"))
        legal=sorted(ref.legal())
        arms={tag:Prepared(world,weights(),bool(tag),2000,scale=unit) for tag in (0,1)}
        for k in range(3):
            w=ref.sample_world(random.Random(f"info-route-audit/{q['id']}/{idx}/{k}"))
            for a in legal:
                rec={t:arm.score(w.clone(),a,182+k) for t,arm in arms.items()}
                if any(r['status'] for r in rec.values()):
                    rows.append(dict(id=q['id'],i=idx,k=k,a=a,status="refused"));continue
                old,new=rec[0],rec[1]
                raw0,d0,n0=replay(w,a,old['path'],unit)
                raw1,d1,n1=replay(w,a,new['path'],unit)
                assert raw0==old['raw'] and raw1==new['raw'] and abs(d1-new['charge'])<1e-7 and n1==new['events']
                rows.append(dict(id=q['id'],i=idx,k=k,a=a,status="ok",different=old['path']!=new['path'],
                                old_raw=raw0,old_charge_afterward=d0,new_raw=raw1,new_charge=d1,
                                root_events=new['root_events'],root_charge=new['root_charge'],old_events=n0,new_events=n1,
                                objective_gain_over_rescored_old=(raw1-d1)-(raw0-d0),
                                old_path_sha=hashlib.sha256(str(old['path']).encode()).hexdigest(),
                                new_path_sha=hashlib.sha256(str(new['path']).encode()).hexdigest()))
    ok=[r for r in rows if r['status']=='ok']
    c=Counter(r['status'] for r in rows)
    summary=dict(counters=c,price_recorded=sum(r['new_events']>0 for r in ok),nonzero=sum(abs(r['new_charge'])>1e-8 for r in ok),
            changed_paths=sum(r['different'] for r in ok),root_hits=sum(r['root_events']>0 for r in ok),
            improved_over_rescore=sum(r['objective_gain_over_rescored_old']>1e-8 for r in ok),
            worsened_over_rescore=sum(r['objective_gain_over_rescored_old']<-1e-8 for r in ok),
            max_gain=max(r['objective_gain_over_rescored_old'] for r in ok))
    (HERE/'route-audit.json').write_text(json.dumps(dict(summary=summary,rows=rows),indent=2)+'\n')
    print(summary)
if __name__=='__main__':main()
