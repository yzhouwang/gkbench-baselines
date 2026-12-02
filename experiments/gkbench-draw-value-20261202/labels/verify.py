"""Replay all natural trajectories and all counterfactual continuations with the unmodified referee."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from collections import Counter
from pathlib import Path
import argparse,base64,ctypes as C,hashlib,json,multiprocessing,os,zlib
from generate import HERE,ROOT,read,config,digest,enc
from gkbench import engine
from gkbench.referee import Referee

def export_to(b,g):
    s=b.session
    s._lib.gk_import(s._core,C.byref(g),C.byref(s._round.md),C.byref(s._round.rd))
    s._dirty()

def state_struct(b,blob):
    return type(b.session._export()).from_buffer_copy(blob)

def original_swap(b,a,row,e):
    # Fisher-Yates permutes positions. Swapping two available grave entries before the real
    # action can independently reconstruct the same post-draw state under the stock kernel.
    c=b.clone();g=state_struct(c,bytes(c.session._export()));grave=list(g.zone[2][:g.zone_n[2]])
    sa=e['pre_order'][row['inside']];sb=e['pre_order'][row['outside']]
    if sa not in grave or sb not in grave:return None
    ia,ib=grave.index(sa),grave.index(sb)
    g.zone[2][ia],g.zone[2][ib]=sb,sa
    export_to(c,g);c.step(a)
    return c

def run(path):
    from npc_runtime import install
    engine.setup();install()
    info=engine.provenance()
    assert info['rules_version']==67 and Path(engine.native()[0].lib._name).resolve()==Path(os.environ['GKMS_ROOT'])/'GakumasCLI/native/build/libgkmscore.dylib'
    data=read(path);game=Referee(config(data['id']),data['seed']).battle
    targets={r['decision']:(r,e) for r,e in zip(data['rows'],data['evidence'],strict=True)}
    checks=Counter(games=1,zero_controls=data['twins'])
    for index,move in enumerate(data['moves_a']):
        a=tuple(move);assert a in list(map(tuple,game.legal()))
        if index in targets:
            row,e=targets[index];p=e['post'];at=game.obs();at['i']=game.steps
            assert row['public_hash']==digest(enc(at)) and row['action']==move
            branch=game.clone()
            blob=zlib.decompress(base64.b64decode(p['state']));g=state_struct(branch,blob)
            export_to(branch,g);branch.steps=p['step'];branch._turn=p['turn'];branch.played=p['played']
            assert digest(enc(branch.obs()))==p['observed']
            # On two prespecified openings per family also check the *intervention itself*
            # against the stock shuffler, independently of the exported transition state.
            if data['slot']<2:
                swapped=original_swap(game,a,row,e)
                if swapped is not None:
                    checks['pregrave_available']+=1
                    if swapped.session.portable_bytes()==branch.session.portable_bytes():
                        assert swapped.obs()==branch.obs()
                        checks['pregrave_exact']+=1
            for m in e['moves_b']:
                action=tuple(m);assert action in list(map(tuple,branch.legal()))
                branch.step(action);checks['b_moves']+=1
            assert branch.finished and branch.score==row['score_b']
            checks['b_continuations']+=1
        game.step(a);checks['natural_moves']+=1
    assert game.finished and game.score==data['score_a'] and all(r['score_a']==game.score for r in data['rows'])
    return checks

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--workers',type=int,default=3);ap.add_argument('--start',type=int,default=0);ap.add_argument('--stop',type=int,default=40)
    a=ap.parse_args();qs=read(HERE/'manifest.json')['questions'];todo=[HERE/'games'/q['family']/f'{s}.json' for q in qs for s in range(a.start,a.stop)]
    assert all(p.is_file() for p in todo)
    results=Counter()
    with ProcessPoolExecutor(a.workers,mp_context=multiprocessing.get_context('spawn')) as pool:
        for f in as_completed([pool.submit(run,p) for p in todo]):results.update(f.result())
    out=dict(**results,rules=67,stock_sha256=digest(Path(os.environ['GKMSCLIGPU_LIB']).read_bytes()),
             start=a.start,stop=a.stop)
    (HERE/f'stock-{a.start}-{a.stop}.json').write_bytes(enc(out)+b'\n');print(out)
if __name__=='__main__':main()
