"""Within an archived natural deal, compare a forced switch and top action with the same, frozen deployed continuation."""
import sys,os,math,random,fcntl,hashlib,time,shutil,json
from pathlib import Path
D=Path(__file__).resolve().parent
G=D.parent/'gkbench-racing-gate-20261214'
sys.path.insert(0,str(G))
from agent import Player,init,loadctx,read,save,HASHES,C,W,PREV,FIVE,Referee,Ctx,torch,warm
from features import inputs,predict
MODEL=read(G/'model.json')
def specs():
    jobs=[];seen=set()
    new={v['seed'] for v in read(D/'panel.json')}
    for f in sorted((G/'labels').glob('*.json')):
        r=read(f)
        assert r['seed'] not in new and r['model_hash']==HASHES[str(r['code'])]
        for t,e in enumerate(r['examples']):
            key=(e['race_screen'],tuple(e['root_moves'][0]),tuple(e['original_move']))
            if key in seen:continue
            seen.add(key)
            jobs.append((f.name,t))
    assert len(jobs)==1637
    return jobs
def ref_for(r):
    return Referee(read(PREV/'questions'/(r['question']+'.json')),r['seed'])
def source(r):
    i=r['index']
    z=read(FIVE/'out/games'/f'{i:03}-c8.json' if r['source']=='a' else PREV/'rows'/f'{i:04}-route.json')
    assert z['replayed'] and all(z[k]==r[k] for k in ('seed','question','model_hash','slot'))
    return z
def fork(r,e,prefix,move,actor):
    ref=ref_for(r)
    name=f"{r['question']}/{r['slot']}"
    ctx=Ctx(ref,ref.loadout_public,10.,random.Random(name+'/algo'),random.Random(name+'/worlds'),actor,r['seed'])
    ctx.obs=ref.obs()
    actor.begin(ctx)
    assert actor.code==r['code'] and not hasattr(ctx,'seed')
    for a in prefix:
        assert tuple(a) in list(map(tuple,ref.obs()['legal']))
        ref.step(a)
    ctx.obs=ref.obs()
    obs={k:v for k,v in ctx.obs.items() if k!='i'}
    assert C.screen_hash(obs)==e['race_screen'] and 4<=C.turns_left(obs)<=6
    assert tuple(move) in list(map(tuple,obs['legal']))
    # Both branches start in the early Racing window; wl2 has never been called.
    # The tournament refreshes at each decision. No previous early plan or score enters it.
    ref.step(move)
    actor.i=len(prefix)+1
    suffix=[move];step=[];late=0;cuts=0
    while not ref.finished:
        assert ref.decisions<300
        ctx.obs=ref.obs()
        if C.turns_left(ctx.obs)<=3 and len(ctx.obs['legal'])>1:late+=1
        start=time.perf_counter()
        d=actor.decide(ctx)
        step.append(time.perf_counter()-start)
        cuts+=int(bool((d.meta or {}).get('cutoff')))
        assert tuple(d.action) in list(map(tuple,ctx.obs['legal']))
        suffix.append(list(d.action));ref.step(d.action)
    assert ref.score>0 and ref.battle.score==ref.score
    # Re-evaluate the entire path with a new native referee, including the forced root.
    rr=ref_for(r)
    for a in prefix+suffix:
        assert tuple(a) in list(map(tuple,rr.obs()['legal']))
        rr.step(a)
    assert rr.finished and rr.score==ref.score
    ev=actor.phase.early.events
    return dict(score=ref.score,moves=suffix,seconds=sum(step),maxstep=max(step,default=0),
        over10=sum(x>10 for x in step),late=late,races=sum(e['race'] for e in ev),late_cut=cuts,
        veto=sum(bool(o.get('proposal')) and not o.get('pick') for o in ev),replayed=True)
def pair(i,job,actor):
    path,j=job;r=read(G/'labels'/path);e=r['examples'][j]
    prev=source(r);prefix=prev['actions'][:e['i']]
    assert e['root_moves'][e['proposal']]==e['original_move'] and e['proposal']>0
    a,b=e['root_moves'][0],e['original_move']
    order=['switch','top'] if i%2 else ['top','switch']
    results={}
    for k in order:results[k]=fork(r,e,prefix,b if k=='switch' else a,actor)
    delta=math.log(results['switch']['score']/results['top']['score'])
    return dict(id=i,file=path,example=j,screen=e['race_screen'],plan=r['plan'],mechanic=r['mechanic'],family=r['family'],
                question=r['question'],seed=r['seed'],position=e['i'],greedy=e['validation_log_gain'],full=delta,
                order=order,worker=min(os.sched_getaffinity(0)),**results)
def start():
    init();actor=Player('gate',MODEL);warm(actor)
    jobs=specs()
    if '--smoke' in sys.argv:
        for label in ('Sense','Logic','Anomaly'):
            i=next(k for k,(f,t) in enumerate(jobs) if (r:=read(G/'labels'/f))['plan']==label and r['examples'][t]['tl']==4)
            d=pair(i,jobs[i],actor)
            print('PASS',i,label,[(d[k]['races'],d[k]['late'],round(d[k]['seconds'],2)) for k in ('top','switch')])
        print('PREFLIGHT OK')
        return
    print('READY',min(os.sched_getaffinity(0)),torch.cuda.get_device_name(),time.strftime('%T'))
    ids=list(range(len(jobs)));random.Random(2612141555).shuffle(ids)
    for i in ids:
        p=D/'tails'/f'{i:04}.json'
        if p.exists():continue
        if (D/'STOP').exists():return
        with p.with_suffix('.lock').open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:continue
            if p.exists():continue
            assert shutil.disk_usage(D).free>3e9
            d=pair(i,jobs[i],actor)
            save(p,d)
            print('OK',i,d['plan'],round(d['top']['seconds']+d['switch']['seconds'],3),d['top']['over10']+d['switch']['over10'],time.strftime('%T'))
    print('DONE',time.strftime('%T'))
if __name__=='__main__':start()
