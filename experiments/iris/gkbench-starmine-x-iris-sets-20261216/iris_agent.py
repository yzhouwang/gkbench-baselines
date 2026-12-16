"""Racing with a learned veto. The gate never receives evaluator IDs or outcomes."""
from pathlib import Path
import math,sys,types,time,hashlib,os,json
D=Path(__file__).resolve().parent.parent/'gkbench-racing-gate-20261214'
OLD=D.parent/'gkbench-racing-32-confirm-20261214'
FIVE=D.parent/'gkbench-racing-five-20261214'
sys.path[:0]=[str(OLD),str(FIVE)]
from racing32 import FastRoute,Batch32,C,check_gain
from burst import CudaPolicy,BlockRunner,race_fast,PREV,W
from slplay import initialize,run_one,save,PANEL
from variants import plain,Batch64
from gkbench.runner import Ctx
from gkbench.referee import Referee
import torch,random,numpy as np
read=W.read
HASHES=read(PREV/'smoke.json')['hashes']
def init():
    initialize()
    assert torch.cuda.is_available() and '5090' in torch.cuda.get_device_name()
def loadctx(row,policy):
    ref=Referee(read(PREV/'questions'/(row['question']+'.json')),row['seed'])
    ctx=Ctx(ref,ref.loadout_public,10.,random.Random(7),random.Random(11),policy,row['seed'])
    ctx.obs=ref.obs()
    policy.begin(ctx)
    return ref,ctx

class Capture(BlockRunner):
    def reset(self,allow_finish):
        super().reset(allow_finish)
        self.scores=None
    def to_end(self,lines):
        first=self.first is None
        super().to_end(lines)
        if first and self.first['first_full']:
            self.scores=[int(z.x.score) for z in lines]
            assert len(self.scores)==8*self.first['first_width']
            assert hashlib.sha256(str(self.scores).encode()).hexdigest()[:24]==self.first['first_hash']

def propose(self,b,legal,obs,tl):
    start=time.monotonic()
    before=self.n_applied
    candidate,meta=race_fast(self,b,legal,obs,tl)
    j=int(meta['pick'])
    assert self.n_applied==before+int(bool(j))
    first=self.burst.first
    first.update(proposal=j)
    if not j:return candidate,meta
    # A switch requires a positive prediction from a complete first batch.
    # Partial rows cannot feed the 47 features. Keep the network move in that case.
    if self.treatment=='gate' and not first['first_full']:
        order,_,_=C.root_policy(self.net,obs,legal,self.cfg.logit_scale)
        first['incomplete_veto']=True
        self.n_applied=before
        meta.update(pick=0,sw=0,ap=0)
        return legal[order[0]],meta
    assert first['first_full'] and self.burst.scores
    order,p,_=C.root_policy(self.net,obs,legal,self.cfg.logit_scale)
    moves=[legal[i] for i in order[:first['first_width']]]
    assert moves[j]==candidate and abs(float(p[order[0]])-meta['p0'])<.0002
    first.update(race_screen=C.screen_hash(obs),root_moves=moves,
        prior=[float(p[i]) for i in order],scores8=self.burst.scores,
        original_move=list(candidate),legal_n=len(legal),votes_left=meta['left'])
    pick=j
    if self.treatment=='gate':
        from features import inputs,predict
        features=inputs(dict(**first,tl=tl,worlds=meta['w']),self.plan_code)
        value=predict(self.learned,features)
        first.update(prediction=value)
        if value<=0:pick=0
    elif self.treatment in ('check','train'):
        if self.treatment=='train' and self.plan_code==4:
            return candidate,meta
        run=self.validator
        run.deadline=start+self.cfg.soft
        run.limit=None
        run.cut=run.cut_clock=False
        n0=run.evals
        try:
            validation,reason=run.block(b,obs,[moves[0],candidate],True)
        finally:
            run.deadline=run.limit=None
            run.cut=run.cut_clock=False
            run.cache.clear()
        gain=check_gain(validation) if validation is not None else None
        first.update(validation=validation,validation_log_gain=gain,validation_cut=reason)
        if gain is None or gain<=1e-12:pick=0
        meta['evals']+=run.evals-n0
        if reason:meta['cut_by']=reason
    else:raise ValueError(self.treatment)
    self.n_applied=before+int(pick!=0)
    meta.update(pick=pick,sw=int(pick!=0),ap=int(pick!=0))
    return moves[pick],meta

class Player(FastRoute):
    def __init__(self,arm,learned=None):
        super().__init__('gpu')
        assert arm in ('train','check','gate','stock','cross','p32')
        self.arm=arm
        self.gate=learned
        self.blocks={}
        self.aux={}
        assert all(HASHES[str(k)]==v for k,v in self.hashes.items())
    def begin(self,ctx):
        # Implement the GPU wrapper per plan, including Logic. The pre-existing mixed route
        # bypasses GPU Racing for code 3. Its Cross policy is a separate comparison here.
        W.Routed.begin(self,ctx)
        k=self.code
        e=self.phase.early
        if self.arm=='cross':
            assert k==3 and e.variant=='base'
            return
        if k not in self.blocks:
            assert W.state_hash(e.net.model.state_dict())==self.hashes[k]
            gpu=CudaPolicy(e.net)
            assert W.state_hash(gpu.model.state_dict())==self.hashes[k]
            self.blocks[k]=Capture(gpu,48)
            self.aux[k]=Batch32(gpu,48)
        e.burst=self.blocks[k]
        e.validator=self.aux[k]
        assert e.burst.net.base is e.net and e.burst.net is e.validator.net
        e.variant='race'
        e.plan_code=k
        e.allow_finish=True
        e.burst.cache.clear()
        e.treatment=self.arm
        e.learned=self.gate
        if self.arm=='train':e.cfg.soft=90.
        else:assert e.cfg.soft==8.
        if self.arm=='p32':
            assert k==4
            e.burst=self.aux[k]
            e.sample_n=32
            e.race_decide=types.MethodType(plain,e)
        else:e.race_decide=types.MethodType(race_fast if self.arm=='stock' else propose,e)

def warm(model):
    for code in ([4] if model.arm=='p32' else [3] if model.arm=='cross' else [2,3,4,3,2]):
        u=next(x for x in PANEL if W.SPECS[x['plan']]['code']==code)
        ref,ctx=loadctx(u,model)
        e=model.phase.early
        assert model.code==code and W.state_hash(e.net.model.state_dict())==model.hashes[code]
        if model.arm=='cross':continue
        obs={k:v for k,v in ctx.obs.items() if k!='i'}
        sample=e.net.compact(obs)
        e.burst.net.forward([sample]*8)
        torch.cuda.synchronize()
        assert W.state_hash(e.burst.net.model.state_dict())==model.hashes[code]
