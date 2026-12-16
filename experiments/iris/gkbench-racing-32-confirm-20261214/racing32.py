"""32 paired Anomaly worlds and a disjoint, two-action validation set. No referee identifiers in the policy."""
from pathlib import Path
import sys,time,types,math,hashlib
import numpy as np
D=Path(__file__).resolve().parent
LAB=D.parent/'gkbench-racing-batch-20261214'
sys.path.insert(0,str(LAB))
from burst import FastRoute,GroupedRunner,RaceRunner,C,Early

SELECTION=32
CONFIRMATION=16
VALIDATE_TAG='independent-confirm-v1'
def width(r,tl,legal):
    assert r.block==8 and r.k==6 and r.cap_evals==700 and r.slope['4']==4.0
    # Freeze the width before increasing the rollout batch size, or the old budget will fit no moves.
    return min(len(legal), r.k, r.cap//8,int(r.cap_evals//(8*r.slope['4']*tl)))

def race_vote(scores,z=1.):
    logs=np.array([[C.log_score(s) for s in row] for row in scores],dtype=np.float64)
    assert logs.shape[1]==SELECTION
    lead=int(np.argmax(logs.mean(axis=1)))
    # First surviving prior rank, just as in the original race. A tied duplicate loses to the lower rank.
    for j in range(lead):
        diff=logs[lead]-logs[j]
        if not diff.any() or float(diff.mean())<=z*float(diff.std(ddof=1))/math.sqrt(len(diff)):
            return j
    return lead

def check_gain(scores):
    a,b=scores
    assert len(a)==len(b)==CONFIRMATION
    return math.fsum(C.log_score(y)-C.log_score(x) for x,y in zip(a,b))/len(a)

class Expired(Exception):pass
class Batch32(GroupedRunner):
    observation=RaceRunner.observation
    trim=RaceRunner.trim

    def forward(self,obs_list):
        # Cache across all arms, not across decision screens. Check time between physical batches.
        if self.deadline-time.monotonic()>1.2:
            return super().forward(obs_list)
        l,v=[],[]
        for i in range(0,len(obs_list),16):
            if time.monotonic()>=self.deadline:raise Expired
            a,b=super().forward(obs_list[i:i+16])
            l.extend(a);v.extend(b)
        return l,v

    def block(self,b,obs,moves,confirm):
        self.cache.clear()
        if time.monotonic()>=self.deadline:return None,'clock'
        # Same four public streams as g8, with NO elimination after any 8-world prefix.
        if confirm:
            worlds=C.worlds(b,obs,VALIDATE_TAG,CONFIRMATION)
        else:
            worlds=[w for k in range(4) for w in C.worlds(b,obs,f'race{k}',8)]
        rows=C.pairs(b,worlds,moves)
        flat=[line for row in rows for line in row]
        try:
            self.to_end(flat)
        except Expired:
            self.cut=self.cut_clock=True
        if self.cut or time.monotonic()>=self.deadline:return None,'clock'
        if not all(x.x.finished and not x.bad and not x.over for x in flat):return None,'invalid'
        return [[int(x.x.score) for x in row] for row in rows],None

def compare32(self,b,legal,obs,tl):
    assert obs['exam']['plan']==4 and tl in (4,5,6)
    start=time.monotonic()
    r=self.race
    run=self.burst
    run.deadline=start+self.cfg.soft
    run.limit=None
    run.cut=run.cut_clock=False
    run.trim()
    self.kept=None
    begin=run.evals
    order,p,_=C.root_policy(self.net,obs,legal,self.cfg.logit_scale)
    run.evals+=1
    size=width(r,tl,legal)
    assert 2<=size<=5
    moves=[legal[i] for i in order[:size]]
    j=0
    proposal=0
    validation=None
    improvement=None
    try:
        scores,reason=run.block(b,obs,moves,False)
        first_elapsed=time.monotonic()-start
        n=run.evals-begin-1
        if scores is not None:
            proposal=race_vote(scores,r.z)
            if proposal:
                validation,reason=run.block(b,obs,[moves[0],moves[proposal]],True)
                if validation is not None:
                    improvement=check_gain(validation)
                    if improvement>1.e-12:j=proposal
    finally:
        run.deadline=run.limit=None
        run.cut=run.cut_clock=False
        run.cache.clear()
    if j:self.n_applied+=1
    run.first=dict(first_full=scores is not None,first_wall=first_elapsed,first_evals=n,first_width=size,
                   root_moves=moves,race_screen=C.screen_hash(obs),selection=scores,proposal=proposal,
                   validation=validation,validation_log_gain=improvement,validation_evals=run.evals-begin-1-n,
                   validation_worlds=CONFIRMATION if validation is not None else 0,
                   stage_cut=('selection' if scores is None else 'confirmation') if reason else None)
    meta=dict(tl=tl,open=1,ap=int(j!=0),sw=int(j!=0),race=1,p0=round(float(p[order[0]]),4),pick=j,
              w=SELECTION if scores is not None else 0,evals=run.evals-begin,cut_by=reason)
    return moves[j],meta

class ConfirmRoute(FastRoute):
    def __init__(self):
        super().__init__('gpu')
        self.batch32=None
    def begin(self,ctx):
        super().begin(ctx)
        if self.code!=4:return
        e=self.phase.early
        if self.batch32 is None:self.batch32=Batch32(e.burst.net,48)
        assert e.burst.net is self.batch32.net
        e.burst=self.batch32
        e.race_decide=types.MethodType(compare32,e)
