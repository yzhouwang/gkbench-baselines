"""Forty additional independent UINet contrast pairs on each frozen transfer screen."""
from pathlib import Path
import os
import sys
os.environ['GK_TAIL_PANEL']='extension'
DEST=Path(__file__).resolve().parent
sys.path.insert(0,str(DEST.parent))
MODE=sys.argv[1]
workspace=DEST.parents[2]
if MODE=='prepare': lib=workspace/'gkbench-draw-value-20261202/labels/libgkmscore-draw.dylib'
elif MODE=='inverse': lib=workspace/'gkbench-draw-value-20261202/labels/libgkmscore-inverse.dylib'
else: lib=Path(os.environ['GKMS_ROOT'])/'GakumasCLI/native/build/libgkmscore.dylib'
os.environ['GKMSCLIGPU_LIB']=os.environ['UINET_NATIVE_LIB']=str(lib)
from common import *
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import csv
import time

DOMAIN='eight-family-cheap-greedy-control-variate-rules67-v1'
@lru_cache
def base(qid):
    c=next(c for c in read(HERE/'cases.json') if c['id']==qid)
    return original(c)
def prior():
    known={r['rng'] for g in read(PAST/'examples/paired.json') for r in g['rows']}
    for folder in (HERE,HERE.parent):
        for x in read(folder/'manifest.json')['jobs']:
            known.add(read(folder/'states'/x['path'])['rng'])
    for path in (HERE/'cases.json',PAST/'examples/cases.json'):
        known.update(c['seed'] for c in read(path))
    for path in (PAST/'labels/manifest.json',PAST/'bench/panel.json'):
        known.update(v for c in read(path)['questions'] for v in c['seeds'])
    return known
def prepare():
    source.init(); known=prior(); jobs=[]
    for case in read(HERE/'cases.json'):
        before=base(case['id']).battle
        action=tuple(case['action'])
        assert source.policy(before)[1]==action
        trials=0
        for i in range(50000):
            rng=int.from_bytes(hashlib.sha256(f"{DOMAIN}/{case['id']}/{i}".encode()).digest()[:4],'big') or 1
            if rng in known:continue
            natural=before.clone();set_rng(natural,rng);swap=natural.clone()
            w=source.instrument(natural,action)
            slots=list(w.before[:w.n])
            if sorted(slots)!=case['pool'] or w.k!=case['k']: continue
            a,b=(slots.index(case[name+'_slot']) for name in ('a','b'))
            if (a<w.k)==(b<w.k):continue
            strings=natural.session._round.strings
            if any((strings[w.id[pos]],w.up[pos])!=(case[k]['id'],case[k]['u']) for pos,k in ((a,'a_card'),(b,'b_card'))):continue
            inside,outside=sorted((a,b))
            swapped=source.instrument(swap,action,(inside,outside)); expected=slots.copy()
            expected[a],expected[b]=expected[b],expected[a]
            assert list(swapped.before[:w.n])==slots and list(swapped.after[:w.n])==expected and swapped.rng_after==w.rng_after
            pair=(natural,swap) if a<w.k else (swap,natural)
            dst=f"{case['id']}/{trials}.json"; p=DEST/'states'/dst
            write(p,dict(slot=trials,id=case['id'],rng=rng,a_natural=a<w.k,inside=inside,outside=outside,
                         a=pack(pair[0]),b=pack(pair[1])))
            jobs.append(dict(path=dst,id=case['id'],rng=rng,slot=trials,sha=sha(p)))
            known.add(rng);trials+=1
            if trials==40:break
        assert trials==40
    assert len({j['rng'] for j in jobs})==len(jobs)==320
    assert not {j['rng'] for j in jobs}.intersection(prior())
    write(DEST/'manifest.json',dict(domain=DOMAIN,cases_sha=sha(HERE/'cases.json'),expensive_sha=sha(HERE/'manifest.json'),
                                    previous_rng_exclusions=len(prior()),jobs=jobs))
def positioned(snap,ref0):
    # Keep the original public exam and fixed history, replace only the preverified successor state.
    b=ref0.battle.clone();s=b.session
    raw=zlib.decompress(base64.b64decode(snap['state']));state=type(s._export()).from_buffer_copy(raw)
    s._lib.gk_import(s._core,C.byref(state),C.byref(s._round.md),C.byref(s._round.rd));s._dirty()
    b._turn=snap['turn'];b.steps=snap['steps'];b.played=snap['played'].copy()
    assert pack(b)==snap
    return b
def one(j):
    source.init()
    p=DEST/'states'/j['path'];assert j['sha']==sha(p)
    d=read(p);ref0=base(d['id']);result={}
    assert Path(ref0.battle.session._lib._name).resolve()==lib.resolve()
    for side in ('a','b'):
        if MODE=='inverse':
            b=ref0.battle.clone();set_rng(b,d['rng']);k=b.session._lib
            k.pre_begin.argtypes=[C.c_void_p,C.c_int,C.c_int];k.pre_begin.restype=None
            k.pre_done.argtypes=[];k.pre_done.restype=C.c_int
            swapped=(side=='a')!=d['a_natural']
            if swapped:k.pre_begin(b.session._core,d['inside'],d['outside'])
            action=next(c['action'] for c in read(HERE/'cases.json') if c['id']==d['id'])
            b.step(tuple(action))
            if swapped:assert k.pre_done()==1
            assert pack(b)==d[side]
            continue
        b=positioned(d[side],ref0)
        if MODE=='roll':
            trace=[];cpu=0.
            while not b.finished:
                t=time.process_time();_,a=source.policy(b);cpu+=time.process_time()-t
                b.step(a);trace.append(a)
            result[side]=dict(score=int(b.score),cpu=cpu,moves=trace)
        elif MODE=='verify':
            r=read(DEST/'receipts'/j['path'])[side]
            for move in r['moves']:
                a=tuple(move);assert a in list(map(tuple,b.legal()));b.step(a)
            assert b.finished and int(b.score)==r['score']
            result[side]=dict(score=r['score'],cpu=r['cpu'],moves=len(r['moves']))
    if MODE=='roll':
        write(DEST/'receipts'/j['path'],dict(id=d['id'],slot=d['slot'],rng=d['rng'],state_sha=j['sha'],**result))
    return j,result
def main():
    if MODE=='prepare':return prepare()
    jobs=read(DEST/'manifest.json')['jobs']
    with ProcessPoolExecutor(int(sys.argv[2]),mp_context=mp.get_context('spawn')) as pool:
        output=list(pool.map(one,jobs,chunksize=4))
    if MODE=='inverse':
        write(DEST/'inverse.json',dict(states=2*len(output),sha=sha(lib)));return
    if MODE=='verify':
        cases={c['id']:c for c in read(HERE/'cases.json')};rows=[];total_moves=0
        for j,r in output:
            a,b=r['a'],r['b'];total_moves+=a['moves']+b['moves']
            rows.append(dict(id=j['id'],family=cases[j['id']]['family'],slot=j['slot'],rng=j['rng'],
                uinet_a=a['score'],uinet_b=b['score'],uinet_difference=a['score']-b['score'],uinet_a_cpu=a['cpu'],uinet_b_cpu=b['cpu']))
        with (DEST/'scores.csv').open('w') as f:
            w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
        write(DEST/'summary.json',dict(pairs=len(rows),trajectories=2*len(rows),moves=total_moves,
              cpu=sum(r['uinet_a_cpu']+r['uinet_b_cpu'] for r in rows),replay_kernel=sha(lib),
              scores_sha=sha(DEST/'scores.csv'), manifest_sha=sha(DEST/'manifest.json'),
              by_screen={qid:sum(r['uinet_difference'] for r in rows if r['id']==qid)/40. for qid in cases}))
        print(read(DEST/'summary.json'),flush=True)
if __name__=='__main__':main()
