"""Dispatch frozen cases. Store each decision and terminal separately for safe resumption."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
import hashlib
import json
import multiprocessing as mp
from pathlib import Path
import socket
from prefixes import HERE, read, write

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def manifest():
    spec=read(HERE/'freeze.json')
    for name,h in spec.items():
        if sha(HERE.parent/name)!=h:raise ValueError(f'Frozen source drift: {name}')
    return sha(HERE/'freeze.json')
def task(job):
    import referee_trial as trial
    stage,key,i=job
    cp=HERE/'cases'/f'{key}.json'
    case=read(cp)
    dp=HERE/'decisions'/f'{key}.json'
    if stage=='decide':
        if case['status']=='no_setup':
            doc=dict(key=key,status='no_setup',actions={},bank=case['bank'])
        else:
            doc=trial.decide_case(case,worlds=4,threads=2,seconds=10)
            assert doc['root_screen']==trial.digest(trial.restore(case).obs())
        write(dp,{**doc,'case_sha':sha(cp),'host':socket.gethostname(),'manifest_sha':sha(HERE/'freeze.json')})
        return key
    decision=read(dp)
    if decision['case_sha']!=sha(cp) or decision['manifest_sha']!=sha(HERE/'freeze.json'):raise ValueError('Decision mismatch')
    distinct=len({tuple(a) for a in decision['actions'].values()})
    if distinct<2:
        raise ValueError('Only materialize distinct-action cells')
    terminal=trial.evaluate(case,decision,i,threads=2)
    path=HERE/'terminals'/key/f'{i}.json'
    write(path,{**terminal,'decision_sha':sha(dp),'host':socket.gethostname(),'manifest_sha':sha(HERE/'freeze.json')})
    return key,i
def main():
    p=argparse.ArgumentParser()
    p.add_argument('stage',choices=('decide','evaluate'))
    p.add_argument('--host',choices=('mac','lan','all'),required=True)
    p.add_argument('--workers',type=int,required=True)
    p.add_argument('--max-conditional',type=int,default=8)
    a=p.parse_args()
    receipt_sha=manifest()
    rows=[read(f) for f in sorted((HERE/'cases').glob('*.json')) if a.host=='all' or read(f)['host']==a.host]
    want={f"{q['id']}-{j}" for q in read(HERE/'panel.json')['questions'] if a.host=='all' or q['host']==a.host for j,_ in enumerate(q['seeds'])}
    assert {q['key'] for q in rows}==want
    jobs=[]
    if a.stage=='decide':
        jobs=[('decide',q['key'],None) for q in rows if not(HERE/'decisions'/f"{q['key']}.json").exists()]
    else:
        for i in range(-1,a.max_conditional):
            for q in rows:
                dp=HERE/'decisions'/f"{q['key']}.json"
                d=read(dp)
                assert d['manifest_sha']==receipt_sha
                if len({tuple(v) for v in d['actions'].values()})>1 and not(HERE/'terminals'/q['key']/f'{i}.json').exists():
                    jobs.append(('evaluate',q['key'],i))
    print(a.stage,len(jobs),flush=True)
    with ProcessPoolExecutor(max_workers=a.workers,mp_context=mp.get_context('spawn')) as pool:
        for f in as_completed([pool.submit(task,j) for j in jobs]):print('done',f.result(),flush=True)
if __name__=='__main__':main()
