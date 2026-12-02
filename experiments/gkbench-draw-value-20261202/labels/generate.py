"""One physical card exchange per observed real recycle, then the same public policy."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
from pathlib import Path
import argparse, base64, ctypes as C, hashlib, json, multiprocessing, os, random, sys, zlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path[:0]=[str(ROOT/'gkbench-baselines-release/algorithms'),str(ROOT/'gkbench-p3-full-20261201'),
              str(ROOT/'gkbench-information-penalty-20261202/value')]
from card_value import scale
from gkbench import engine
from gkbench.referee import Referee

def read(path):return json.loads(path.read_bytes())
def enc(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def digest(value):return hashlib.sha256(value).hexdigest()
class Witness(C.Structure):
    _fields_=[('n',C.c_int),('k',C.c_int),('inside',C.c_int),('outside',C.c_int),
              *[(k,C.c_int*256) for k in ('before','after','id','up')],
              ('rng_before',C.c_uint32),('rng_after',C.c_uint32)]

@lru_cache(maxsize=1)
def init():
    from npc_runtime import install
    from ghl_uinet_prior import PublicPolicy
    engine.setup();install()
    assert engine.provenance()['rules_version']==67
    return PublicPolicy(threads=1)

@lru_cache(maxsize=None)
def config(qid):return read(ROOT/'gkbench-p3-full-20261201/questions'/f'{qid}.json')

def policy(b):
    o=b.obs();o['i']=b.steps
    legal=o['legal']
    if len(legal)==1:return o,tuple(legal[0])
    probs=init().probabilities(o)
    return o,tuple(legal[max(range(len(legal)),key=probs.__getitem__)])

def instrument(b,action,swap=None):
    lib=b.session._lib
    if not getattr(lib,'draw_bound',False):
        lib.draw_begin.argtypes=[C.c_void_p,C.c_int,C.c_int,C.c_int];lib.draw_begin.restype=None
        lib.draw_finish.argtypes=[C.POINTER(Witness)];lib.draw_finish.restype=None
        lib.draw_bound=True
    lib.draw_begin(b.session._core,int(swap is not None),*(swap or (0,0)))
    witness=Witness()
    try:b.step(action)
    finally:lib.draw_finish(C.byref(witness))
    return witness

def run(q,slot):
    seed=q['seeds'][slot];target=HERE/'games'/q['family']/f'{slot}.json'
    if target.exists():return 0
    init();b=Referee(config(q['id']),seed).battle
    moves=[];rows=[];evidence=[];twin=0
    while not b.finished:
        obs,a=policy(b);i=b.steps
        before=b.clone()
        witness=instrument(b,a)
        moves.append(a)
        n,k=witness.n,witness.k
        if not n:continue
        assert list(witness.before[:n])==list(witness.after[:n]) and witness.rng_before==witness.rng_after
        key=f"{q['id']}/{seed}/{i}"
        rng=random.Random('causal-draw-positions-v1/'+key)
        inside,outside=rng.randrange(k),rng.randrange(k,n)
        if slot==0:
            same=before.clone();same_w=instrument(same,a)
            assert bytes(same_w)==bytes(witness) and same.session.search_key()==b.session.search_key()
            assert same.obs()==b.obs();twin+=1
        assert before.obs()|{'i':before.steps}==obs
        other=before
        witnessed=instrument(other,a,(inside,outside))
        assert witness.n==witnessed.n and witness.k==witnessed.k and witness.rng_before==witnessed.rng_before==witnessed.rng_after
        natural=list(witness.before[:n]);actual=list(witnessed.after[:n])
        assert natural==list(witnessed.before[:n]) and len(natural)==len(set(natural))
        expected=natural[:];expected[inside],expected[outside]=expected[outside],expected[inside]
        assert expected==actual and natural[inside]!=natural[outside]
        strings=b.session._round.strings
        def card(p):
            return dict(id=strings[witness.id[p]],u=int(witness.up[p]))
        root_hash=digest(enc(obs));root_scale=scale(obs)
        # Replay the intervened public continuation on the unmodified engine from the post-draw checkpoint.
        state=other.session._export()
        checkpoint=base64.b64encode(zlib.compress(bytes(state),1)).decode()
        snapshot=dict(state=checkpoint,observed=digest(enc(other.obs())),step=i+1,
                      played=other.played.copy(),turn=other._turn)
        suffix=[]
        while not other.finished:
            _,next_action=policy(other)
            suffix.append(next_action);other.step(next_action)
        row=dict(family=q['family'],id=q['id'],collection=q['collection'],plan=q['plan'],split=q['split'],
                 screen=key,public_hash=root_hash,root_scale=root_scale,seed=seed,decision=i,batch=0,
                 n=n,k=k,inside=inside,outside=outside,turn=obs['exam']['turn'],limit=obs['exam']['limit'],
                 exam=obs['exam'],num=obs['num'],action=a,card_a=card(inside),card_b=card(outside),
                 score_b=other.score)
        rows.append(row)
        evidence.append(dict(post=snapshot,moves_b=suffix,pre_order=natural,post_order=actual,rng=witness.rng_before))
    for r in rows:r['score_a']=b.score
    game=dict(id=q['id'],family=q['family'],seed=seed,slot=slot,moves_a=moves,score_a=b.score,
              twins=twin,rows=rows,evidence=evidence)
    target.parent.mkdir(parents=True,exist_ok=True)
    tmp=target.with_suffix('.tmp');tmp.write_bytes(enc(game));tmp.replace(target)
    return len(rows)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--workers',type=int,default=5);ap.add_argument('--start',type=int,default=0);ap.add_argument('--stop',type=int,default=40)
    a=ap.parse_args();qs=read(HERE/'manifest.json')['questions']
    with ProcessPoolExecutor(a.workers,mp_context=multiprocessing.get_context('spawn')) as pool:
        jobs=[pool.submit(run,q,s) for s in range(a.start,a.stop) for q in qs if not (HERE/'games'/q['family']/f'{s}.json').exists()]
        n=0
        for k,f in enumerate(as_completed(jobs),1):
            n+=f.result()
            if k%50==0:print(f'{k}/{len(jobs)} starts; {n} labels',flush=True)
    print('completed',len(jobs),n)
if __name__=='__main__':main()
