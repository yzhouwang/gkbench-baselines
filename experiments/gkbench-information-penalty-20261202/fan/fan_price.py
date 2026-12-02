"""Frozen FanBudget allocation and public reconciliation with a pathwise draw price."""
from collections import Counter
from contextvars import ContextVar
import ctypes as C
from dataclasses import dataclass
import importlib.util
import math
from pathlib import Path
import sys
import time

HERE=Path(__file__).resolve().parent
STUDY=HERE.parent
ROOT=STUDY.parent
ALGORITHMS=ROOT/'gkbench-baselines-release/algorithms'
sys.path[:0]=[str(STUDY/'native'),str(STUDY/'value'),str(ALGORITHMS)]

from card_value import scale,weights
from ghl_public_history_p3 import Line
from ghl_p3 import canonical_world,decision_seed
from penalty_native import Prepared

# The stock FanBudget object used as the benchmark keeps its original module
# globals. This second module uses the same decide/collect implementation.
source=importlib.util.spec_from_file_location('_fan_price_upstream',ALGORITHMS/'ghl_fan_budget.py')
release=importlib.util.module_from_spec(source)
source.loader.exec_module(release)
stock_rule_scores=release.rule_scores

@dataclass
class Frame:
    active: bool
    magnitude: float
    counters: Counter
    debug: list|None

@dataclass
class PricedLine(Line):
    prefix_price: float=0.
    prefix_events: int=0
    raw: int=0
    full_price: float=0.
    events: int=0
    ancestry: tuple=()
    origin: object=None

frame=ContextVar('fan_information_price')

def inspect_ledger(lib,session):
    val,num=C.c_double(),C.c_int()
    lib.gk_info_state(session._core,C.byref(val),C.byref(num))
    return val.value,num.value

def begin(p,session):
    arr=p.weights
    p.lib.gk_info_begin(session._core,arr,len(arr) if arr is not None else 0,p.scale)

def extend_one(p,session,action):
    if p.weights is None:
        session.step(action,observe=False)
        return 0.,0
    begin(p,session)
    try:
        session.step(action,observe=False)
        return inspect_ledger(p.lib,session)
    finally:
        p.lib.gk_info_clear()

def solve(p,worker,line):
    prior=p.prior
    session=line.session
    # The surviving prefix is accounted for by the outer line. Resetting this
    # private core before each GNRPA call ensures the solver prices its new
    # suffix exactly once, independent of the core's previous physical path.
    begin(p,session)
    try:
        path,stats=worker.policy_search(session,transitions=p.transitions,seed=182+line.world,
                                        prior=prior,stabilization=3)
        if stats['status']==0 and path:
            v,n=C.c_double(),C.c_int()
            p.lib.gk_info_best(C.byref(v),C.byref(n))
            return tuple(path),int(stats['best_score']),v.value,n.value,0
        # Match the release's greedy fallback and charge its actual executed path.
        from GakumasCLI.scenario.exam_session import greedy_policy
        child=session.clone()
        route=[]
        while not child.finished:
            pick=greedy_policy(child,list(child.deck.hand))
            action=('end',) if pick is None else ('play',int(pick))
            route.append(action)
            child.step(action,observe=False)
        price,count=inspect_ledger(p.lib,child)
        return tuple(route),int(child.state.score),price,count,1
    finally:
        p.lib.gk_info_clear()


class PriceSearch(release.WorldSearch):
    def __init__(self,threads,n,deadline,prepared,ctx):
        super().__init__(threads,n,deadline)
        self.priced=prepared; self.ctx=ctx

    def _audit(self,child):
        if self.ctx.debug is None:return
        # Developer-only independent route replay. Reconstruct from untouched
        # pre-root copy, following both forced/reconciled prefix and suffix.
        p=self.priced;s=child.origin.clone();begin(p,s)
        try:
            for a in (*child.ancestry,*child.path):
                assert a in s.legal_actions()
                s.step(a,observe=False)
            charge,events=inspect_ledger(p.lib,s)
            assert s.finished and int(s.state.score)==child.raw
            assert abs(charge-child.full_price)<1e-6 and events==child.events
            assert abs(child.score-(s.state.score-charge))<1e-6
            self.ctx.debug.append((int(s.state.score),charge,events))
        finally:p.lib.gk_info_clear()

    def _complete_group(self,lines):
        jobs=[]
        for line in lines:
            worker=self.priced._worker(line.session)
            jobs.append((line,self.pool.submit(solve,self.priced,worker,line)))
        self.stats['native_searches']+=len(jobs)
        for line,job in jobs:
            path,raw,price,n,fallback=job.result()
            line.path=path;line.raw=raw;line.full_price=line.prefix_price+price
            line.events=line.prefix_events+n;line.score=raw-line.full_price
            self.stats['search_fallbacks']+=fallback
            self.ctx.counters['priced_searches']+=int(line.events>0)
            self.ctx.counters['native_fallbacks']+=fallback

    def complete(self,lines):
        release._check(self.deadline)
        if self.deadline is None or self.deadline-time.monotonic()>1.:
            self._complete_group(lines)
        else:
            for offset in range(0,len(lines),self.threads):
                release._check(self.deadline)
                self._complete_group(lines[offset:offset+self.threads])
        release._check(self.deadline)

    def after(self,lines,action,*,clone):
        children=[];repair=[]
        for line in lines:
            session=line.session.clone() if clone else line.session
            initial=not isinstance(line,PricedLine)
            parent_price=0. if initial else line.prefix_price
            parent_count=0 if initial else line.prefix_events
            price,n=extend_one(self.priced,session,action)
            child=PricedLine(session,line.world,prefix_price=parent_price+price,prefix_events=parent_count+n)
            if self.ctx.debug is not None:
                child.ancestry=(action,) if initial else (*line.ancestry,action)
                child.origin=line.session if initial else line.origin
            self.ctx.counters['priced_prefix_steps']+=int(n>0)
            if session.finished:
                child.raw=int(session.state.score);child.events=child.prefix_events
                child.full_price=child.prefix_price;child.score=child.raw-child.full_price
            elif line.path and line.path[0]==action:
                child.path=line.path[1:]; child.score=line.score
                child.raw=line.raw;child.full_price=line.full_price;child.events=line.events
                self.ctx.counters['reused_suffixes']+=1
                if not child.path:raise ValueError("Native proposal exhausted before terminal state")
            else:
                if not initial:self.ctx.counters['repaired_suffixes']+=1
                repair.append(child)
            children.append(child)
        self.complete(repair)
        if self.ctx.debug is not None:
            for l in children:self._audit(l)
        return children


def price_vectors(ctx,actions,threads,deadline,*,worlds=16,seed=None,mode='reverse',log_inner=False,on_complete=None):
    if log_inner:
        raise ValueError("The released FanBudget always uses arithmetic inner reconciliation")
    legal=sorted(map(tuple,ctx.obs['legal']));chosen=sorted(set(map(tuple,actions)))
    if not chosen or not set(chosen).issubset(legal):raise ValueError("Invalid candidate list")
    seed=decision_seed(ctx.obs) if seed is None else seed
    f=frame.get()
    result={};stats={'native_searches':0}
    try:
        release._check(deadline)
        base=canonical_world(ctx.worlds(1)[0],seed)
        if sorted(map(tuple,base.legal_actions()))!=legal:raise ValueError("Masked actions differ")
        samples=release.make_worlds(base,seed,mode,count=worlds)
        # Same round-prior table ordering as the release; each block has its own
        # per-drink cache. Dense learned card weights are shared across blocks.
        p=Prepared(base,weights(),f.active,10000,scale=f.magnitude)
        search=PriceSearch(threads,worlds,deadline,p,f)
        for action in chosen:
            release._check(deadline);vs=[None]*worlds
            search.collect(search.after(samples,action,clone=True),vs,False)
            release._check(deadline)
            if any(v is None or not math.isfinite(v) for v in vs):raise ValueError("Invalid score vector")
            result[action]=tuple(vs)
            f.counters['negative_vectors']+=sum(v<0 for v in vs)
            f.counters['returned_cells']+=len(vs)
            if on_complete:on_complete(result)
    except release._Expired:stats['cutoff']=1
    if 'search' in locals():stats.update(search.stats)
    return result,stats


def price_rules(vectors,logits,mode,weights=None):
    # Preserve signed corrected returns for all arithmetic stages. Only a
    # high-entropy log comparison needs a nonnegative return domain.
    if mode!='arithmetic':
        neg=sum(v<0 for vs in vectors.values() for v in vs)
        if neg:
            frame.get().counters['clipped_log_inputs']+=neg
            vectors={a:tuple(max(0.,v) for v in vs) for a,vs in vectors.items()}
    return stock_rule_scores(vectors,logits,mode,weights)

release.fan_root_vectors=price_vectors
release.rule_scores=price_rules


class FanPriceOff(release.FanBudget):
    name='fan-budget-recycle-price-off'
    title='共前缀预算搜索（关罚） / FanBudget without draw pricing'
    enabled=False
    def decide(self,ctx):
        # Value features are solely functions of the real public root. Both arms
        # keep that same unit for every world, action and reconciliation repair.
        f=Frame(self.enabled,scale(ctx.obs) if self.enabled else 1.,Counter(),getattr(self,'audit',None))
        token=frame.set(f)
        try:
            decision=super().decide(ctx)
        finally:frame.reset(token)
        decision.meta['info_price']=dict(f.counters)
        return decision

class FanPriceOn(FanPriceOff):
    name='fan-budget-recycle-price-on'
    title='重洗抽牌罚分共前缀预算搜索 / Recycle-Priced FanBudget'
    enabled=True
