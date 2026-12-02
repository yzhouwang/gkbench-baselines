from common import *

def main():
    source.init()
    seen = 0
    for j in read(HERE/'manifest.json')['jobs']:
        d=read(HERE/'states'/j['path']);c=d['case']
        ref=original(c)
        lib=ref.battle.session._lib
        lib.pre_begin.argtypes=[C.c_void_p,C.c_int,C.c_int];lib.pre_begin.restype=None
        lib.pre_done.argtypes=[];lib.pre_done.restype=C.c_int
        for side in ('a','b'):
            b=ref.battle.clone();set_rng(b,d['rng'])
            natural=(side=='a')==d['a_natural']
            if not natural: lib.pre_begin(b.session._core,d['inside'],d['outside'])
            b.step(tuple(c['action']))
            if not natural: assert lib.pre_done()==1
            assert pack(b)==d[side]
            seen+=1
    write(HERE/'inverse.json',dict(bit_identical=seen))
if __name__=='__main__': main()
