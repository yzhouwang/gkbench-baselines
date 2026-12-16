"""Frozen Starmine-X implementation with a selectable public early search; GKBench local v67."""
from pathlib import Path
from hashlib import sha256
import os,json,sys,time,random,argparse,traceback,fcntl,platform
import torch
from gkbench import engine
from gkbench.algos.base import Algorithm
from gkbench.runner import play_episode
from phase import PhaseSearch
from rls.cross import CrossPlayer
from rls import core as C
from race import Race,RacePlayer

D=Path(__file__).resolve().parent
E=D.parent/'gkbench-asp-race-fast-20261212'
ARM=['aug','asp','aug-race','asp-race','asp-once']
PAIRS=json.loads((E/'routes.json').read_text())['nets']
PANEL=json.loads((D/'panel.json').read_text())
MODELS=Path('/data/asp/models')
def sha(f):return sha256(Path(f).read_bytes()).hexdigest()
def initialize():
 torch.set_num_threads(1)
 torch.set_num_interop_threads(1)
 assert sha(os.environ['GKMSCLIGPU_LIB'])=='18fdb5a9775ac785a4ede1a56fff9903c699e8bc4902e082348915dbc96be1f1'
 engine.setup()
 assert engine.provenance()['rules_version']==67
 assert sha(D/'panel.json')==json.loads((D/'fresh.json').read_text())['digest']
 for f in PAIRS.values():
  for typ in ('ckpt','onnx'): assert sha(MODELS/f[typ])==f[typ+'_sha256']

class Early(CrossPlayer):
 race_decide=RacePlayer.race_decide
 def begin(self):
  super().begin()
  self.race=Race()
  self.events=[]
  self.taken=False
 def decide(self,b,legal):
  tl=C.turns_left(b.obs())
  if self.variant!='base' and not self.taken and self.race.lo<=tl<=self.race.hi:
   self.runner.cache.clear()
   a,meta=self.race_decide(b,legal,b.obs(),tl)
   if meta['pick'] and self.variant=='once':
    self.taken=True
    # As in Step0.real_cross: fresh bookkeeping, resume normal Cross at the next step.
    super().begin()
  else:
   a,meta=super().decide(b,legal)
  self.events.append(dict(tl=tl,race=meta.get('race',0),pick=meta.get('pick'),p0=meta['p0'],
        evals=meta['evals'],worlds=meta.get('w'),cut=meta.get('cut_by',meta.get('abstain'))))
  return a,meta

class Player(Algorithm):
 name='offline-asp-search'
 needs_gkms=True
 def __init__(self,model):
  super().__init__()
  f=PAIRS[model]
  self.model=model
  self.phase=PhaseSearch(MODELS/f['ckpt'],MODELS/f['onnx'],E/'vendor/params/roll8-1turn.json')
  saved=self.phase.early
  self.phase.early=Early(saved.net,saved.cfg,None,3,10.,grouped=True)
 def begin(self,ctx):
  assert ctx.obs['exam']['plan'] in (2,3,4) and ctx.budget==10 and not hasattr(ctx,'seed')
  self.phase.early.variant=self.variant
  self.phase.begin(ctx)
  self.pos=[]
  self.i=0
 def decide(self,ctx):
  recs=self.phase.early.events
  before=len(recs)
  d=self.phase.decide(ctx)
  if len(recs)>before:recs[-1]['i']=self.i
  self.i+=1
  return d

def run_one(algorithm,arm,u):
 model,_,variant=arm.partition('-')
 assert model==algorithm.model
 algorithm.variant=variant or 'base'
 q=u['question']
 payload=json.loads((D/'questions'/(q+'.json')).read_text())
 problem=dict(id=q,set="hif",family=u['family'],loadout=payload)
 cpu,wall=time.process_time(),time.monotonic()
 ep=play_episode(problem,dict(index=u['slot'],seed=u['seed'],split="practice"),algorithm,10.,keep_obs=False)
 cpu,wall=time.process_time()-cpu,time.monotonic()-wall
 if ep['err'] or not ep['final']['finished']:raise RuntimeError((q,u['slot'],arm,ep['err']))
 steps=ep['steps']
 times=[x['step_ms'] for x in steps]
 recs=algorithm.phase.early.events
 swaps=[s for s in recs if s['race'] and s['pick']]
 if variant=='once':assert len(swaps)<=1
 if not variant:assert not any(s['race'] for s in recs)
 return dict(arm=arm,**u,**ep['final'],exam_sha=ep['exam_sha'],cpu=cpu,wall=wall,step_ms=times,
        actions=[s['action'] for s in steps],host=platform.node(),worker=next(iter(os.sched_getaffinity(0))),
        races=sum(s['race'] for s in recs),swaps=len(swaps),early_cut=sum(s['cut']=='clock' for s in recs),
        race_cap=sum(s['cut']=='limit' for s in recs),late_cut=sum(bool((s['algo_meta'] or {}).get('cutoff')) for s in steps),
        over10=sum(t>10000 for t in times),events=recs)

def save(file,row):
 tmp=file.with_suffix(f'.{os.getpid()}.tmp')
 tmp.write_text(json.dumps(row,separators=(',',':'))+'\n')
 tmp.replace(file)

