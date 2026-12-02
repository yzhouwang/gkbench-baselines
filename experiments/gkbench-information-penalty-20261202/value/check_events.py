"""Independently sum the stock routine's actual consumed physical-card batch at a recycle.

An action may trigger multiple distinct draw calls, so its final hand cannot identify
the number of freshly shuffled cards charged by the first draw call. A diagnostic
observer at the stock zpop loop exports its actual take, order, IDs and upgrade tiers.
The production hook is elsewhere, at deck_shuffle return, before that loop.
"""
import ctypes as C
import hashlib,json
from pathlib import Path
from card_value import HERE,scale,weights
from drift import ROOT,read,init,bind,dense_weights

def main():
    from gkbench.referee import Referee
    init();priced=nonzero=zero_full=guarded=0;maxerr=0.;example=None;families={};nmodels=0
    for line in (HERE/'drift-games.jsonl').open():
        row=json.loads(line)
        if 'error' in row:continue
        ref=Referee(read(ROOT/'gkbench-p3-full-20261201/questions'/f"{row['id']}.json"),row['seed'])
        world=ref.battle.session;lib=bind(world._lib);dense=dense_weights(world,weights());total=0.
        assert 'trace' in str(lib._name)
        lib.gk_trace_reset.argtypes=[];lib.gk_trace_reset.restype=None
        lib.gk_trace_count.argtypes=[];lib.gk_trace_count.restype=C.c_int
        lib.gk_trace_row.argtypes=[C.c_int]+[C.POINTER(C.c_int)]*4;lib.gk_trace_row.restype=None
        strings=world._round.strings
        for ai,z in enumerate(row['moves']):
            action=tuple(z);unit=scale(ref.obs())
            val=C.c_double();cnt=C.c_int();lib.gk_trace_reset()
            lib.gk_info_begin(world._core,dense,len(dense),unit)
            try:
                ref.step(action);lib.gk_info_state(world._core,C.byref(val),C.byref(cnt))
            finally:lib.gk_info_clear()
            num=lib.gk_trace_count();assert 0<=num<=32
            separate=0.;nontrivial=0
            for j in range(num):
                n=C.c_int();k=C.c_int();ids=(C.c_int*256)();ups=(C.c_int*256)()
                lib.gk_trace_row(j,C.byref(n),C.byref(k),ids,ups)
                n,k=n.value,k.value
                assert 0<k<=n
                w=weights();values=[w.get((strings[ids[p]],ups[p]),w.get((strings[ids[p]],0),0.)) for p in range(n)]
                if k==n:zero_full+=1;continue
                inc=unit*(sum(values[:k])-k/n*sum(values));separate+=inc;nontrivial+=1;priced+=1
                families[row['family']]=families.get(row['family'],0)+1
                if abs(inc)>1e-7:
                    nonzero+=1
                    if example is None:
                        example=dict(id=row['id'],seed=row['seed'],action_index=ai,physical=n,consumed=k,computed=inc,native_step_points=val.value)
            assert nontrivial==cnt.value,(row['id'],ai,nontrivial,cnt.value)
            err=abs(separate-val.value);maxerr=max(maxerr,err)
            assert err<=max(1e-7,unit*1e-11),(row['id'],row['seed'],ai,separate,val.value)
            total+=val.value;guarded+=int(not num);nmodels+=1
        assert ref.score==row['score'] and abs(total-row['raw'])<1e-7
    out=dict(replayed_games=240,checked_transitions=nmodels,priced_batches=priced,nonzero_priced_batches=nonzero,
             all_cards_taken_zero_batches=zero_full,steps_with_no_physical_recycle=guarded,max_abs_difference=maxerr,
             counts_by_family=families,example=example)
    assert priced>0 and nonzero>0
    (HERE/'event-check.json').write_text(json.dumps(out,indent=2)+'\n');print(out)
if __name__=='__main__':main()
