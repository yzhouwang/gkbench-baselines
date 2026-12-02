from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
from selection import HERE,WORK,one
import json,sys
if __name__=='__main__':
    qs=json.loads((WORK/'gkbench-six-20261201/bench/panel.json').read_bytes())['questions']
    out=HERE/'receipts'
    slot=int(sys.argv[1]) if len(sys.argv)>1 else 0
    assert slot in (0,1)
    jobs=[(q,slot,'card_only','wall',2,out) for q in qs if q['specialty'] in ('CONCENTRATION','FULL_POWER')]
    assert len(jobs)==8
    with ProcessPoolExecutor(max_workers=4,mp_context=mp.get_context('spawn')) as pool:
        for receipt in pool.map(one,jobs):print(receipt,flush=True)
