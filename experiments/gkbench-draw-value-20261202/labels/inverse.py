"""Independently reproduce the first draw intervention before the stock Fisher–Yates shuffle."""
import argparse,ctypes as C,hashlib,json,multiprocessing,os,shutil,subprocess,tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from collections import Counter
import base64,zlib
HERE=Path(__file__).resolve().parent
os.environ['GKMSCLIGPU_LIB']=os.environ['UINET_NATIVE_LIB']=str(HERE/'libgkmscore-inverse.dylib')
from generate import config,read,enc,digest
from gkbench import engine
from gkbench.referee import Referee

HOOK="""
static thread_local Core *pre_target;
static thread_local int pre_i,pre_j,pre_hit;
static inline void pre_swap(Core *c,int count) {
    const int n=zlen(c,Z_DECK);
    if (c!=pre_target || pre_hit || count<=0 || count>=n || n>256 || c->R->synchro) return;
    pre_hit=1;
    int pos[256];for(int i=0;i<n;i++) pos[i]=i;
    uint32_t rng=c->g.rng;
    for(int size=n;size>1;size--){
        const unsigned j=(uint64_t(rng)*uint32_t(size))>>32;
        int v=pos[j];pos[j]=pos[size-1];pos[size-1]=v;
        rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;
    }
    if(pre_i<0||pre_i>=count||pre_j<count||pre_j>=n){pre_hit=-1;return;}
    int i=pos[pre_i],j=pos[pre_j];
    auto &z=c->g.zone[Z_DECK];int16_t temp=z[i];z[i]=z[j];z[j]=temp;
}
"""
API="""
extern "C" {
GK_API void pre_begin(void *c,int i,int j){pre_target=static_cast<Core*>(c);pre_i=i;pre_j=j;pre_hit=0;}
GK_API int pre_done(){pre_target=nullptr;return pre_hit;}
}
"""

def build():
    src=Path(os.environ['GKMS_ROOT'])/'GakumasCLI/native'
    with tempfile.TemporaryDirectory() as folder:
        folder=Path(folder)
        for f in src.glob('*.h'):shutil.copy(f,folder/f.name)
        d=(src/'core_deck.h').read_text();prefix='// deck.py _draw\n';spot='            deck_shuffle(c);\n            if (zlen(c, Z_DECK) == 0)'
        assert d.count(spot)==d.count(prefix)==1
        d=d.replace(prefix,HOOK+prefix).replace(spot,'            pre_swap(c, count - nd);\n'+spot)
        (folder/'core_deck.h').write_text(d);(folder/'api.cpp').write_text((src/'api.cpp').read_text()+API)
        dst=Path(os.environ['GKMSCLIGPU_LIB'])
        subprocess.run(['clang++','-O3','-ffp-contract=off','-std=c++17','-shared','-pthread','-fPIC',str(folder/'api.cpp'),'-o',str(dst)],check=True)
        print(digest(dst.read_bytes()))

def replay(path):
    from npc_runtime import install
    engine.setup();install()
    g=read(path);b=Referee(config(g['id']),g['seed']).battle
    lib=b.session._lib;assert 'inverse' in str(lib._name)
    lib.pre_begin.argtypes=[C.c_void_p,C.c_int,C.c_int];lib.pre_begin.restype=None
    lib.pre_done.argtypes=[];lib.pre_done.restype=C.c_int
    rows={r['decision']:(r,e) for r,e in zip(g['rows'],g['evidence'],strict=True)}
    for i,m in enumerate(g['moves_a']):
        if i in rows:
            r,e=rows[i];child=b.clone();lib.pre_begin(child.session._core,r['inside'],r['outside'])
            child.step(tuple(m));assert lib.pre_done()==1
            expected=zlib.decompress(base64.b64decode(e['post']['state']))
            assert bytes(child.session._export())==expected,(path,i)
            assert digest(enc(child.obs()))==e['post']['observed']
        b.step(tuple(m))
    assert b.score==g['score_a']
    return len(rows)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('mode',choices=['build','check']);ap.add_argument('--start',type=int,default=0);ap.add_argument('--stop',type=int,default=40)
    a=ap.parse_args()
    if a.mode=='build':return build()
    qs=read(HERE/'manifest.json')['questions'];jobs=[HERE/'games'/q['family']/f'{s}.json' for q in qs for s in range(a.start,a.stop)]
    with ProcessPoolExecutor(2,mp_context=multiprocessing.get_context('spawn')) as pool:
        compared=sum(pool.map(replay,jobs,chunksize=3))
    out=dict(natural_games=len(jobs),bit_identical_post_action_states=compared,start=a.start,stop=a.stop,
             inverse_library_sha256=digest(Path(os.environ['GKMSCLIGPU_LIB']).read_bytes()))
    (HERE/f'inverse-{a.start}-{a.stop}.json').write_bytes(enc(out)+b'\n');print(out)
if __name__=='__main__':main()
