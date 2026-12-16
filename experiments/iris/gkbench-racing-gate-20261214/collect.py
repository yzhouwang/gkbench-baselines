"""Replay archived public prefixes. Obtain labels for nominated moves on a different simulator stream."""
from agent import *
import fcntl,shutil
def tasks():
    for i,u in enumerate(read(OLD/'panel.json')):
        yield 'a',i,u,FIVE/'out/games'/f'{i:03}-c8.json'
    for i,u in enumerate(PANEL):
        if u['plan']!='Anomaly':
            yield 'sl',i,u,PREV/'rows'/f'{i:04}-route.json'
def sample(model,task):
    source,i,u,path=task
    prev=read(path)
    assert prev['replayed'] and all(prev[k]==v for k,v in u.items())
    ref,ctx=loadctx(u,model)
    assert prev['model_hash']==model.hashes[model.code]
    eligible={e['i']:e for e in prev['events'] if 4<=e['tl']<=6}
    if source=='a':eligible={j:e for j,e in eligible.items() if e['proposal']}
    if u['plan']=='Sense':eligible={j:e for j,e in eligible.items() if e['pick'] or e['cut'] or not e['worlds']}
    probes=[];n=0;skip=0
    for j,a in enumerate(prev['actions']):
        ctx.obs=ref.obs()
        if j in eligible:
            n+=1
            e=eligible[j]
            model.i=j
            move=model.decide(ctx).action
            r=model.phase.early.events[-1]
            assert r['i']==j and r['race'] and r['tl']==e['tl']
            if r['proposal']:
                if source=='a':
                    if not (r['race_screen']==e['race_screen'] and r['original_move']==e['original_move'] and list(r['root_moves'][0])==e['root_moves'][0]):
                        skip+=1
                    else:
                        r.update(validation=e['validation'],validation_log_gain=e['validation_log_gain'])
                if r.get('validation'):
                    assert check_gain(r['validation'])==r['validation_log_gain']
                    probes.append(r)
                elif source!='a':skip+=1
        assert tuple(a) in list(map(tuple,ctx.obs['legal']))
        ref.step(a)
    assert ref.finished and ref.battle.score==prev['score'] and n==len(eligible)
    return dict(**u,source=source,index=i,code=model.code,model_hash=prev['model_hash'],scanned=n,
                unpriced=skip,examples=probes,worker=min(os.sched_getaffinity(0)))
def main():
    init();model=Player('train');warm(model)
    tasks0=list(tasks());assert len(tasks0)==960
    if '--dev' in sys.argv:
        for name in ('Sense','Anomaly','Logic','Sense'):
            for task in tasks0:
                if task[2]['plan']!=name:continue
                row=sample(model,task)
                print('smoke',name,row['index'],row['scanned'],len(row['examples']),row['unpriced'])
                if row['examples']:break
            else:raise ValueError(name)
        print('PASS')
        return
    random.Random(12142026).shuffle(tasks0)
    print('READY',min(os.sched_getaffinity(0)),torch.cuda.get_device_name(),time.strftime('%T'))
    for task in tasks0:
        p=D/'labels'/f'{task[0]}-{task[1]:04}.json'
        if p.exists():continue
        with p.with_suffix('.lock').open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:continue
            if p.exists():continue
            assert shutil.disk_usage(D).free>3e9
            row=sample(model,task)
            save(p,row)
            print('OK',row['plan'],row['index'],row['scanned'],len(row['examples']),row['unpriced'],time.strftime('%T'))
    print('DONE',time.strftime('%T'))
if __name__=='__main__':main()
