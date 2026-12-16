"""All six arms start independently; no score, action or prefix reuse in the game comparison."""
from schedule import ARMS
from tails import *
from agent import run_one
from advantage import score
import features
from features import inputs
from slplay import PANEL
models=read(D/'models.json')
TEST=read(D/'panel.json')
order=read(D/'order.json')
def apply(weights,x):return score(weights,x)
def load():
    init()
    assert set(models)==set(ARMS)-{'aug'} and models['lin_greedy']==MODEL
    assert W.sha(D/'panel.json')==read(D/'fresh.json')['digest']
    assert len(TEST)==len(order)==960
    assert not {r['seed'] for r in TEST}&{r['seed'] for r in PANEL+read(G/'panel.json')}
    # All other parts of the prior agent and scorer remain frozen.
    features.predict=apply
    m=Player('gate',MODEL)
    warm(m)
    aug=W.Control()
    return m,aug
def verify(u,k,i,pos,r):
    assert r['mode']==k and r['index']==i and r['position']==pos
    assert r['model_hash']==(W.BASE if k=='aug' else HASHES[str(r['code'])])
    W.verify(u,r,'aug' if k=='aug' else 'route',r['model_hash']) if k=='aug' or u['plan']!='Logic' else verify_logic(u,r)
    assert r['races']==sum(e['race'] for e in r['events'])
    assert all(bool(e['race'])==(k!='aug' and 4<=e['tl']<=6) for e in r['events'])
    for e in r['events']:
        if not e['race']:continue
        if not e['proposal']:
            assert not e['pick']
            continue
        p=score(models[k],inputs(e,r['code']))
        assert abs(e['prediction']-p)<1.e-12 and e['pick']==(e['proposal'] if p>0 else 0)
        assert list(e['root_moves'][e['pick']])==list(r['actions'][e['i']])
def verify_logic(u,r):
    assert r['code']==3 and r['late']=='aug' and r['arm']=='route'
    assert all(r[k]==v for k,v in u.items())
    assert r['exam_sha']==hashlib.sha256(str(u['seed']).encode()).hexdigest()[:12]
    ref=ref_for(u)
    assert ref.obs()['exam']['plan']==3
    for a in r['actions']:
        assert tuple(a) in list(map(tuple,ref.obs()['legal']))
        ref.step(a)
    assert r['finished'] and ref.finished and ref.score==r['score']>0
def one(m,aug,u,k,i,pos):
    if k=='aug':model=aug
    else:
        model=m;m.gate=models[k]
    start=time.time()
    r=run_one(model,'aug' if k=='aug' else 'aug-route',u)
    r.update(mode=k,index=i,position=pos,code=model.code,arm='aug' if k=='aug' else 'route',
        model_hash=W.BASE if k=='aug' else model.hashes[model.code],late=model.late_name,start_ts=start,end_ts=time.time())
    verify(u,k,i,pos,r)
    r['replayed']=True
    return r
def smoke(m,aug):
    for t in read(PREV/'parity-cases.json'):
        u=dict(question=t['question'],family=t['question'],seed=t['seed'],slot=t['k'],plan=t['plan'])
        r=one(m,aug,u,'aug',-1,-1)
        assert r['score']==t['score'] and hashlib.sha1(json.dumps(r['actions']).encode()).hexdigest()==t['moves']
        print('Anchor matches',t['plan'])
    for label in ('Logic','Anomaly','Sense'):
        # Reconstruct an archived gate decision and verify every classifier dispatch.
        r=next(v for f in sorted((G/'out').glob('*-gate.json')) if (v:=read(f))['plan']==label and any(a.get('proposal') for a in v['events']))
        e=next(a for a in r['events'] if a.get('proposal'))
        for arm in ARMS[:-1]:
            m.gate=models[arm]
            ref,ctx=loadctx(r,m)
            for a in r['actions'][:e['i']]:ref.step(a)
            ctx.obs=ref.obs();m.i=e['i']
            act=m.decide(ctx).action
            event=m.phase.early.events[-1]
            assert event['race_screen']==e['race_screen'] and event['first_hash']==e['first_hash']
            assert event['proposal']==e['proposal']
            assert event['pick']==(event['proposal'] if score(models[arm],inputs(e,r['code']))>0 else 0)
            assert tuple(event['root_moves'][event['pick']])==tuple(act)
            if arm=='lin_greedy':assert tuple(act)==tuple(r['actions'][e['i']])
            print('Gate matches',label,arm,event['pick'])
    print('PREFLIGHT OK')
def main():
    m,aug=load()
    if '--smoke' in sys.argv:return smoke(m,aug)
    cpu=min(os.sched_getaffinity(0))
    print('READY',cpu,torch.cuda.get_device_name(0),time.strftime('%T'))
    out=D/'out'
    for i in sorted(range(len(TEST)),key=lambda i:TEST[i]['plan']!='Anomaly'):
        u=TEST[i]
        if u['plan']=='Anomaly' and cpu>=16:continue
        done=out/f'{i:04}.done'
        if done.exists():continue
        with done.with_suffix('.lock').open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:continue
            if done.exists():continue
            paths={a:out/f'{i:04}-{a}.json' for a in order[i]}
            assert set(paths)==set(ARMS)
            if any(p.exists() and read(p)['worker']!=cpu for p in paths.values()):continue
            for j,k in enumerate(order[i]):
                if (D/'STOP').exists():return
                assert shutil.disk_usage(D).free>3e9
                if paths[k].exists():
                    verify(u,k,i,j,read(paths[k]));continue
                r=one(m,aug,u,k,i,j)
                save(paths[k],r)
                ev=[e for e in r['events'] if e['race']]
                print('OK',i,k,round(r['wall'],3),r['over10'],r['over_steps'],len(ev),sum(e['first_full'] for e in ev),
                     sum(bool(e.get('proposal')) for e in ev),r['swaps'],u['plan'],time.strftime('%T'))
            done.touch()
    print('DONE',cpu,time.strftime('%T'))
if __name__=='__main__':main()
