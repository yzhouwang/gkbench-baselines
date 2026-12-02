"""Thread-safe adapter for one decision's frozen public card-weight table.

Each score call consumes one private hypothetical-world clone. Only the custom
kernel's corrected return is supplied as the root objective. SearchResult
continues to carry the original integer score of the chosen route.
"""
import ctypes as C
from functools import lru_cache
import math
from threading import RLock

LOCK = RLock()
DPtr = C.POINTER(C.c_double)
IPtr = C.POINTER(C.c_int)
_WEIGHT_CACHE = []


def dense_weights(world, weights):
    rnd=world._round
    with LOCK:
        for md,source,arr in _WEIGHT_CACHE:
            if md is rnd.md and source is weights:
                return arr
        n=rnd.md.n_cards
        arr=(C.c_double*n)()
        for i in range(n):
            row=rnd.md.cards[i]
            arr[i]=float(weights.get((rnd.strings[row.id],int(row.upg)),0.))
            if not math.isfinite(arr[i]):
                raise ValueError("All public card weights must be finite")
        # Keep identity and C storage alive, bound memory across rounds.
        _WEIGHT_CACHE.insert(0,(rnd.md,weights,arr))
        del _WEIGHT_CACHE[8:]
        return arr


@lru_cache(maxsize=8)
def bind(lib):
    for name,args in [("gk_info_begin",[C.c_void_p,DPtr,C.c_int,C.c_double]),
                      ("gk_info_state",[C.c_void_p,DPtr,IPtr]),("gk_info_best",[DPtr,IPtr]),
                      ("gk_info_clear",[])]:
        fn=getattr(lib,name)
        fn.restype=None;fn.argtypes=args
    return lib


class Prepared:
    def __init__(self,canonical_world,weights,enabled,transitions,scale=1.):
        from uinet import engine
        from uinet.teacher import search
        self.lib=bind(canonical_world._lib)
        self.reference=search()
        self.prior=engine.prior()
        self.weights=dense_weights(canonical_world,weights) if enabled else None
        self.scale=float(scale)
        if not math.isfinite(self.scale):
            raise ValueError("Non-finite public scale")
        self.transitions=int(transitions)
        if self.transitions<1:
            raise ValueError("An expansion budget is required")
        self.workers={}

    def _worker(self,session):
        from ghl_p3 import _round_search
        key=tuple(session.drinks)
        with LOCK:
            if key not in self.workers:
                self.workers[key]=_round_search(self.reference,session,self.prior)
            return self.workers[key]

    def score(self,world_private_clone,action,seed):
        world=world_private_clone
        if world._lib is not self.lib:
            raise ValueError("Search and simulation must share their native kernel")
        lib=self.lib
        values=self.weights
        lib.gk_info_begin(world._core,values,len(values) if values is not None else 0,self.scale)
        try:
            world.step(tuple(action),observe=False)
            charge,count=C.c_double(),C.c_int()
            lib.gk_info_state(world._core,C.byref(charge),C.byref(count))
            root_charge,root_events=charge.value,count.value
            if world.finished:
                raw=int(world.state.score)
                return dict(value=raw-root_charge,raw=raw,events=root_events,root_events=root_events,
                            charge=root_charge,root_charge=root_charge,expansions=0,rollouts=0,status=0,path=())
            worker=self._worker(world)
            path,stats=worker.policy_search(world,transitions=self.transitions,seed=seed,
                                           prior=self.prior,stabilization=3)
            lib.gk_info_best(C.byref(charge),C.byref(count))
            raw=int(stats['best_score'])
            return dict(value=raw-charge.value,raw=raw,charge=charge.value,events=count.value,
                        root_events=root_events,root_charge=root_charge,status=stats['status'],
                        reason=(stats.get('unsup_line'),stats.get('unsup_info')),
                        expansions=stats['expansions'],rollouts=stats['rollouts'],path=path)
        finally:
            lib.gk_info_clear()
