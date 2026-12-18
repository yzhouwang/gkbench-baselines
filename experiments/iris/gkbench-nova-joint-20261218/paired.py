"""Offline 10 s paired HIF Core runner. Original rollout/reference, two independent agent instances."""
from joint import *
from features import predict,inputs
import os,shutil,fcntl,traceback
from collections import Counter
OUT=ROOT/'out'
def verify(r,u,k):
    assert r['code']==4 and r['model_hash']==HASHES['4']
    assert r['mode']==k and r['late']==W.SPECS['Anomaly']['base'] and r['finished']
    assert all(r[z]==v for z,v in u.items())
    assert r['exam_sha']==hashlib.sha256(str(u['seed']).encode()).hexdigest()[:12]
    assert len(r['step_ms'])==len(r['actions'])==r['decisions']
    assert sum(t>10000 for t in r['step_ms'])==r['over10']
    assert sum(e['race'] for e in r['events'])==r['races']
    b=Referee(read(PREV/'questions'/(u['question']+'.json')),u['seed'])
    events={e['i']:e for e in r['events']}
    searches=set()
    old=None
    for i,act in enumerate(r['actions']):
        obs=b.battle.obs();a=tuple(act)
        free=len(obs['legal'])>1
        tl=C.turns_left(obs)
        assert (i in events)==(free and tl>3) and a in list(map(tuple,obs['legal']))
        if tl<=3:old=None
        if i in events:
            e=events[i]
            assert tl==e['tl'] and bool(e['race'])==(4<=tl<=6)
            tr=e.get('joint')
            want=k=='joint' and tl in (4,5,6) and (tl not in searches or old is not None)
            assert bool(tr)==want
            if tr:
                assert tr['old']==old and tr['search']==(tl not in searches)
                assert tr['screen']==C.screen_hash(obs) and tuple(tr['chosen'])==a
                assert tr['changed']==(tuple(tr['stock'])!=a)
                assert tr['stock_pick']==e['pick']
                if tr['search']:searches.add(tl)
                if tr['status']=='accept':
                    assert tr['delta']>.001+.25*tr['se'] and tr['winner']>0
                    chosen,prog=tr['menu'][tr['winner']]
                    assert tuple(chosen)==a and prog==tr['new']
                elif tr['status']=='carry':assert tuple(tr['suggest'])==a
                else:assert not tr['changed'] and tr['new'] is None
                old=tr['new']
            if e['race']:
                assert e['first_full']==(e['worlds']>=8)
                assert e['incumbent_z']==e['applied_z']==1
                if e.get('proposal'):
                    assert C.screen_hash(obs)==e['race_screen']
                    assert e['first_hash']==hashlib.sha256(str(e['scores8']).encode()).hexdigest()[:24]
                    v=predict(GATE,inputs(e,4));assert abs(v-e['prediction'])<1e-10
                    assert e['pick']==(e['proposal'] if v>0 else 0)
                    assert tuple(e['root_moves'][e['pick']])==(tuple(tr['stock']) if tr else a)
                else:assert not e['pick']
        b.step(a)
    assert b.finished and b.battle.score==r['score']>0

def main():
    OUT.mkdir(exist_ok=True)
    cpu=min(os.sched_getaffinity(0));assert len(os.sched_getaffinity(0))==1
    check=read(ROOT/'panel_check.json')
    assert W.sha(ROOT/'fresh.json')==check['panel'] and W.sha(ROOT/'order.json')==check['schedule']
    panel=read(ROOT/'fresh.json');order=read(ROOT/'order.json')
    assert len(panel)==len(order)==352 and len(set(u['seed'] for u in panel))==352
    assert Counter(Counter(u['question'] for u in panel).values())==Counter({32:11})
    assert all(r['index']==i and len(r['arms'])==2 and set(r['arms'])=={'iris','joint'} for i,r in enumerate(order))
    assert all(u['mechanic']=='full_power' and u['plan']=='Anomaly' for u in panel)
    sh=W.sha(ROOT/'joint.py')
    actors=models()
    print('READY',cpu,torch.cuda.get_device_name(),time.strftime('%T'),sh)
    for i,u in enumerate(panel):
        if (ROOT/'STOP').exists():return
        done=OUT/f'{i:04}.done'
        if done.exists():continue
        # Use only performance cores for the four most expensive loadouts.
        if cpu>=16 and u['question'] in ('AS-XPRY8BRF','AS-WA3NCQXP','AS-BYF8GGWR','AS-P8NM4YAA'):continue
        with done.with_suffix('.lock').open('a') as fl:
            try:fcntl.flock(fl,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:continue
            if done.exists():continue
            paths={k:OUT/f'{i:04}-{k}.json' for k in order[i]['arms']}
            if any(p.exists() and read(p)['worker']!=cpu for p in paths.values()):continue
            print('BEGIN',i,u['question'],time.strftime('%T'))
            try:
                for pos,arm in enumerate(order[i]['arms']):
                    assert shutil.disk_usage(ROOT).free>2.5e9
                    path=paths[arm]
                    if path.exists():
                        r=read(path)
                        assert r['experiment_sha']==sh and r['position']==pos and r['replayed']
                        verify(r,u,arm)
                        continue
                    actor=actors[arm];start=time.time()
                    r=run_one(actor,'aug-route',u)
                    e=actor.phase.early
                    assert (e.race.block,e.race.wmax,e.race.cap,e.race.cap_evals,e.race.hard,e.race.k)==(8,32,192,700,1.25,6)
                    r.update(mode=arm,experiment_sha=sh,index=i,position=pos,code=actor.code,arm='route',late=actor.late_name,
                             model_hash=actor.hashes[actor.code],start_ts=start,end_ts=time.time())
                    verify(r,u,arm);r['replayed']=True
                    r.pop('host',None)
                    save(path,r)
                    print('DONE',i,arm,r['over10'],round(r['wall'],3),max(r['step_ms']),time.strftime('%T'))
                done.touch()
            except Exception:
                traceback.print_exc()
                print('ERROR',i,cpu,time.strftime('%T'))
                if os.getenv('STRICT')=='1':raise
    print('COMPLETE',cpu,time.strftime('%T'))
if __name__=='__main__':main()
