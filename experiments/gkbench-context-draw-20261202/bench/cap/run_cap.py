"""Identical per-decision and per-game CPU caps on preselected first-seed triplets."""
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import multiprocessing as mp
import os
from pathlib import Path
import time
from timer import CappedPolicy,base,run,runner,scorer
HERE=Path(__file__).resolve().parent
def seal(arm):
    p=HERE.parent/f'{arm}-freeze.json'
    manifest=base.read(p)
    for name,want in manifest.items():
        if name not in ('engine','onnx'):
            assert runner.sha(run.ROOT/name)==want,name
    manifest['engine']=runner.sha(Path(os.environ['GKMSCLIGPU_LIB']))
    manifest['onnx']=runner.sha(Path(os.environ['GKMS_UINET_MODEL']))
    for f in (HERE/'run_cap.py',HERE/'timer.py'):
        manifest[str(f.relative_to(run.ROOT))]=runner.sha(f)
    dst=HERE/f'{arm}-freeze.json'
    if dst.exists():assert base.read(dst)==manifest
    else:runner.write(dst,manifest)
    return runner.sha(dst)
def triplet(job):
    q,order,digests=job
    base.HERE,base.STUDY,base.PANEL_SHA=HERE,run.PANEL,run.DIGEST
    base.scorer=scorer
    runner.IsolatedPolicy=CappedPolicy
    events=[]
    for arm in order:
        args=(q,0,arm,'wall',2,HERE/'receipts')
        now=time.time_ns()
        result=base.play((args,digests[arm]))
        if result[-1]!='done':raise RuntimeError(result)
        events.append((arm,now,time.time_ns()))
        print(*result,flush=True)
    runner.write(HERE/'timing'/(q['id']+'.json'),events)
def main():
    assert runner.sha(run.PANEL)==run.DIGEST
    qs=sorted(base.read(run.PANEL)['questions'],key=lambda q:hashlib.sha256(('context-capped-order-v1/'+q['family']).encode()).hexdigest())
    digests={a:seal(a) for a in run.ARMS}
    jobs=[(q,run.ORDERS[i%6],digests) for i,q in enumerate(qs)]
    schedule={'families':{q['family']:order for q,order,_ in jobs},'workers':2,'arm_hashes':digests,'order_domain':'context-capped-order-v1'}
    dest=HERE/'schedule.json'
    if dest.exists():assert base.read(dest)['arm_hashes']==digests
    else:runner.write(dest,schedule)
    with ProcessPoolExecutor(2,mp_context=mp.get_context('spawn')) as pool:
        for f in as_completed([pool.submit(triplet,job) for job in jobs if not (HERE/'timing'/(job[0]['id']+'.json')).exists()]):
            f.result()
if __name__=='__main__':main()
