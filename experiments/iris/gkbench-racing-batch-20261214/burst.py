"""Accelerated first complete block for the Dec 14 route. No change to root, tournament, sampler or wl2."""
import sys,copy,json,time,hashlib,types
from pathlib import Path
import numpy as np
import torch
HERE=Path(__file__).resolve().parent
PREV=HERE.parent/'gkbench-hif-mix-routed-20261214'
BASE=HERE.parent/'gkbench-asp-race-fast-20261212'
sys.path.insert(0,str(PREV))
import worker as W
from slplay import Early, C
from rls.grouped_rollout import GroupedRunner
from accelerate import SpeedNet, RaceRunner

class CudaPolicy:
    """Static cache on CPU (FP32); batch rollout attention on the GPU. Narrow votes rechecked on CPU."""
    def __init__(self,base):
        self.base=base
        self.enc=base.enc
        self.model=copy.deepcopy(base.model).to('cuda').eval()
        self.rescored=self.votes=self.changed=0

    @torch.inference_mode()
    def forward(self,samples):
        from uinet.encode2 import collate
        m=self.model
        raw=collate(samples,None,gather=False)
        th=self.base._static()[torch.as_tensor(raw['t_idx'])]
        t={k:torch.as_tensor(v).to('cuda',non_blocking=True) for k,v in raw.items() if k!='t_idx'}
        features=th.to('cuda',non_blocking=True)+m.ext(t['t_ext'])+m.kind_emb(t['t_kind'])
        logit,_,v=m._rest(t['g_num'], t['g_cat'],t['st_kind'],t['st_num'],t['t_kind'],features,t['a_tok'],t['t_rel'])
        z=logit.float().cpu().numpy()
        self.votes+=len(z)
        if z.shape[1]>1:
            top=np.partition(z,-2,axis=1)[:,-2:]
            tight=np.flatnonzero(top[:,1]-top[:,0]<=.001)
            if len(tight):
                original,_=C.G.Net.forward(self.base,[samples[i] for i in tight])
                self.rescored+=len(tight)
                self.changed+=int((original.argmax(1)!=z[tight].argmax(1)).sum())
                z[tight,:original.shape[1]]=original
        # No value estimate enters Racing. Only terminal returns are used.
        return z,np.zeros((len(samples),5),np.float32)

class BlockRunner(GroupedRunner):
    observation=RaceRunner.observation
    trim=RaceRunner.trim
    def reset(self,allow_finish):
        self.allow_finish=allow_finish
        self.cache.clear()
        self.first=None
        self.start_n=self.evals
        self.t0=time.perf_counter()
        self.c0=time.process_time()
        self.saved_hits=self.hits
        self.saved_misses=self.misses
        self.saved_rescored=self.net.rescored
    def to_end(self,lines):
        if self.first is not None:
            return super().to_end(lines)
        bound=self.limit
        if self.allow_finish:self.limit=None
        try: super().to_end(lines)
        finally:self.limit=bound
        first_wall=time.perf_counter()-self.t0
        first_cpu=time.process_time()-self.c0
        valid=[ln.x.finished and not ln.bad and not ln.over for ln in lines]
        terminals=[ln.x.score if ok else None for ln,ok in zip(lines,valid)]
        assert len(lines)%8==0 and bound-self.start_n-1==875
        self.first=dict(first_width=len(lines)//8,first_wall=first_wall,first_cpu=first_cpu,
             first_evals=self.evals-self.start_n-1,first_hits=self.hits-self.saved_hits,
             first_misses=self.misses-self.saved_misses,first_rescored=self.net.rescored-self.saved_rescored,
             first_full=all(valid) and not self.cut,first_done=sum(valid),
             first_hash=hashlib.sha256(str(terminals).encode()).hexdigest()[:24])
        assert self.first['first_evals']==self.first['first_hits']+self.first['first_misses']
        if not self.allow_finish:assert self.first['first_evals']<=875

def race_fast(self,b,legal,obs,tl):
    saved=self.runner
    target=self.burst
    target.reset(self.allow_finish)
    self.runner=target
    try:
        a,meta=Early.race_decide(self,b,legal,obs,tl)
        expected=min(len(legal),self.race.k,self.race.cap//8,int(self.race.cap_evals//(8*self.race.slope[str(obs['exam']['plan'])]*tl)))
        assert target.first and target.first['first_width']==expected,(expected,target.first)
        if target.first['first_full']:assert meta['w']>=8
        return a,meta
    finally:
        self.runner=saved

def record(self,b,legal):
    a,meta=Early.decide(self,b,legal)
    if meta.get('race'):
        self.events[-1].update(self.burst.first)
    return a,meta

class FastRoute(W.Routed):
    def __init__(self,mode):
        super().__init__()
        self.mode=mode
        self.prepared={}
        if mode.startswith('gpu'):
            torch.set_float32_matmul_precision('highest')
            torch.backends.cudnn.allow_tf32=False
            assert torch.cuda.is_available()
        if mode!='stock':
            for phase in self.phases.values():
                e=phase.early
                e.race_decide=types.MethodType(race_fast,e)
                e.decide=types.MethodType(record,e)
    def begin(self,ctx):
        super().begin(ctx)
        if self.code==3 or self.mode=='stock':return
        e=self.phase.early
        assert self.hashes[self.code]==W.read(PREV/'smoke.json')['hashes'][str(self.code)]
        if self.code not in self.prepared:
            assert W.state_hash(e.net.model.state_dict())==self.hashes[self.code]
            fast=CudaPolicy(e.net) if self.mode.startswith('gpu') else SpeedNet(e.net,quant=True,guard=.20)
            self.prepared[self.code]=BlockRunner(fast,48)
        e.burst=self.prepared[self.code]
        e.allow_finish=not self.mode.endswith('-strict')
        assert e.burst.net.base is e.net and e.race.block==8 and e.cfg.soft==8
        e.burst.cache.clear()
