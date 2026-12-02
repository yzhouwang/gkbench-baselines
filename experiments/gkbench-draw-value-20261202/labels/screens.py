"""Recover each complete public feature vector using the stock referee and the saved natural moves."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import gzip,multiprocessing,os
HERE=Path(__file__).resolve().parent
os.environ['GKMSCLIGPU_LIB']=os.environ['UINET_NATIVE_LIB']=str(Path(os.environ['GKMS_ROOT'])/'GakumasCLI/native/build/libgkmscore.dylib')
from generate import config,read,enc,digest
from gkbench import engine
from gkbench.referee import Referee
def get(q):
    from npc_runtime import install
    engine.setup();install()
    rows=[]
    for slot,seed in enumerate(q['seeds']):
        data=read(HERE/'games'/q['family']/f'{slot}.json')
        b=Referee(config(q['id']),seed).battle;cases={r['decision']:r for r in data['rows']}
        for i,a in enumerate(data['moves_a']):
            if i in cases:
                obs=b.obs();obs['i']=b.steps
                row=cases[i];assert digest(enc(obs))==row['public_hash']
                rows.append(enc(dict(screen=row['screen'],public_hash=row['public_hash'],obs=obs))+b'\n')
            b.step(tuple(a))
        assert b.finished and b.score==data['score_a']
    return b''.join(rows)
if __name__=='__main__':
    qs=read(HERE/'manifest.json')['questions'];target=HERE/'screens.jsonl.gz'
    with ProcessPoolExecutor(3,mp_context=multiprocessing.get_context('spawn')) as pool:
        with target.with_suffix('.tmp').open('wb') as raw:
            with gzip.GzipFile(fileobj=raw,mode='wb',mtime=0,compresslevel=4) as out:
                for blob in pool.map(get,qs):out.write(blob)
    target.with_suffix('.tmp').replace(target)
    print(digest(target.read_bytes()))
