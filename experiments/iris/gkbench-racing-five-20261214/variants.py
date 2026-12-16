"""Single-variable Racing controls. Keep the prior GPU runner unmodified."""
from pathlib import Path
import sys,math,time,types
import numpy as np
ROOT=Path(__file__).resolve().parent
HISTORY=ROOT.parent/'gkbench-racing-32-confirm-20261214'
sys.path.insert(0,str(HISTORY))
from racing32 import FastRoute,C,Batch32,Expired,check_gain,width,race_vote
from burst import race_fast

class Batch64(Batch32):
    def select(self,b,obs,moves):
        self.cache.clear()
        if time.monotonic()>=self.deadline:return None,'clock'
        worlds=[w for k in range(8) for w in C.worlds(b,obs,f'race{k}',8)]
        rows=C.pairs(b,worlds,moves)
        flat=[ln for row in rows for ln in row]
        try:self.to_end(flat)
        except Expired:self.cut=self.cut_clock=True
        if self.cut or time.monotonic()>=self.deadline:return None,'clock'
        if not all(ln.x.finished and not ln.bad and not ln.over for ln in flat):return None,'invalid'
        return [[int(ln.x.score) for ln in row] for row in rows],None

def vote(scores):
    if len(scores[0])==32:return race_vote(scores,1.)
    logs=np.array([[C.log_score(s) for s in row] for row in scores],dtype=np.float64)
    assert logs.shape[1]==64
    lead=int(np.argmax(logs.mean(axis=1)))
    for j in range(lead):
        diff=logs[lead]-logs[j]
        if not diff.any() or float(diff.mean())<=float(diff.std(ddof=1))/math.sqrt(64):return j
    return lead

def plain(self,b,legal,obs,tl):
    assert obs['exam']['plan']==4 and tl in (4,5,6)
    start=time.monotonic()
    run=self.burst
    run.deadline=start+self.cfg.soft
    run.limit=None
    run.cut=run.cut_clock=False
    run.trim()
    self.kept=None
    begin=run.evals
    order,p,_=C.root_policy(self.net,obs,legal,self.cfg.logit_scale)
    run.evals+=1
    size=width(self.race,tl,legal)
    assert 2<=size<=5 and self.race.z==1.
    moves=[legal[i] for i in order[:size]]
    try:
        if self.sample_n==32:
            scores,reason=run.block(b,obs,moves,False)
        else:
            scores,reason=run.select(b,obs,moves)
        elapsed=time.monotonic()-start
        j=vote(scores) if scores is not None else 0
    finally:
        run.deadline=run.limit=None
        run.cut=run.cut_clock=False
        run.cache.clear()
    if j:self.n_applied+=1
    run.first=dict(first_full=scores is not None,first_wall=elapsed,first_evals=run.evals-begin-1,first_width=size,
                   root_moves=moves,race_screen=C.screen_hash(obs),selection=scores,proposal=j,
                   stage_cut='selection' if reason else None)
    meta=dict(tl=tl,open=1,ap=int(j!=0),sw=int(j!=0),race=1,p0=round(float(p[order[0]]),4),pick=j,
              w=self.sample_n if scores is not None else 0,evals=run.evals-begin,cut_by=reason)
    return moves[j],meta

def sequential_confirm(self,b,legal,obs,tl):
    # Let the installed g8 controller do its exact adaptive race, including its native tie handling.
    start=time.monotonic()
    before=self.n_applied
    candidate,meta=race_fast(self,b,legal,obs,tl)
    elapsed=time.monotonic()-start
    proposal=int(meta['pick'])
    assert self.n_applied==before+int(proposal!=0)
    scores=reason=gain=None
    evals=0
    moves=None
    j=proposal
    chosen=candidate
    if proposal:
        # Recover rank zero only for switches. The CPU root and public features are unchanged.
        order,p,_=C.root_policy(self.net,obs,legal,self.cfg.logit_scale)
        moves=[legal[i] for i in order[:self.burst.first['first_width']]]
        assert moves[proposal]==candidate and abs(float(p[order[0]])-meta['p0'])<.0002
        run=self.validator
        run.deadline=start+self.cfg.soft
        run.limit=None
        run.cut=run.cut_clock=False
        n0=run.evals
        try:
            scores,reason=run.block(b,obs,[moves[0],candidate],True)
        finally:
            run.deadline=run.limit=None
            run.cut=run.cut_clock=False
            run.cache.clear()
        evals=run.evals-n0
        if scores is not None:gain=check_gain(scores)
        if gain is None or gain<=1.e-12:
            j=0
            chosen=moves[0]
    self.n_applied=before+int(j!=0)
    self.burst.first.update(proposal=proposal,root_moves=moves,race_screen=C.screen_hash(obs),
         selected_time=elapsed,validation=scores,validation_log_gain=gain,validation_evals=evals,
         validation_worlds=16 if scores is not None else 0,original_move=list(candidate),
         original_cut=meta.get('cut_by'),stage_cut='confirmation' if reason else
         ('selection' if not self.burst.first['first_full'] else None))
    meta.update(pick=j,ap=int(j!=0),sw=int(j!=0),evals=meta['evals']+evals)
    if reason:meta.update(cut_by=reason)
    return chosen,meta

class Variant(FastRoute):
    def __init__(self,arm):
        super().__init__('gpu')
        assert arm in ('c8','p32','p64')
        self.arm=arm
        self.aux=None
    def begin(self,ctx):
        super().begin(ctx)
        assert self.code==4
        e=self.phase.early
        if self.aux is None:
            self.aux=(Batch64 if self.arm=='p64' else Batch32)(e.burst.net,48)
        assert e.burst.net is self.aux.net
        if self.arm=='c8':
            e.validator=self.aux
            e.race_decide=types.MethodType(sequential_confirm,e)
        else:
            e.burst=self.aux
            e.sample_n=int(self.arm[1:])
            e.race_decide=types.MethodType(plain,e)
