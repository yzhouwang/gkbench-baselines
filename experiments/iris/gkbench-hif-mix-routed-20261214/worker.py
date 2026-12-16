"""Public-plan routing. Keep the local evaluator, seed and question metadata outside the policy."""
from pathlib import Path
import fcntl,hashlib,json,os,shutil,sys,time
import torch
from slplay import D,PANEL,MODELS,PAIRS,Player,initialize,run_one,save,sha
from gkbench.referee import Referee

def read(f):return json.loads(f.read_bytes())
SPECS=read(D/'models.json')
BY_CODE={s['code']:s for s in SPECS.values()}
ARMS=('aug','route')
BASE=PAIRS['aug']['ckpt_sha256']
def order(u):
    k=int(hashlib.sha256(u['question'].encode()).hexdigest(),16)
    return ARMS if (k+u['slot'])%2==0 else ARMS[::-1]
def state_hash(sd):
    h=hashlib.sha256()
    for k,v in sorted(sd.items()):
        h.update(k.encode())
        h.update(v.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()

def clear(e):
    e.runner.cache.clear()
    e.net.enc.table.reset()
    e.net._emb=None
    assert e.runner.net is e.net

class Control(Player):
    def __init__(self):
        super().__init__('aug')
    def begin(self,ctx):
        self.code=ctx.obs['exam']['plan']
        self.late_name='aug'
        clear(self.phase.early)
        super().begin(ctx)

class Routed(Player):
    def __init__(self):
        super().__init__('aug')
        self.phases={'aug':self.phase,'asp':Player('asp').phase}
        self.states={}
        self.hashes={}
        self.loaded={}
        for code,s in BY_CODE.items():
            ck=MODELS/s['ckpt']
            assert sha(ck)==s['sha256']
            orig=self.phases[s['base']].early.net.model.state_dict()
            if code==4:
                assert PAIRS['asp']['ckpt_sha256']==s['sha256']
                ck=D.parent/'gkbench-score-night-20261214'/'models'/s['new_file']
                assert sha(ck)==s['new_hash']
            expert=torch.load(ck,map_location='cpu',weights_only=False)['state_dict']
            assert set(orig)==set(expert)
            combo={}
            for k,v in orig.items():
                z=expert[k]
                assert v.shape==z.shape and v.dtype==z.dtype
                if v.is_floating_point():
                    combo[k]=torch.lerp(v,z,.5)
                    assert torch.isfinite(combo[k]).all()
                else:
                    assert torch.equal(v,z)
                    combo[k]=v.clone()
            self.hashes[code]=state_hash(combo)
            assert self.hashes[code] not in [state_hash(orig),state_hash(expert)]
            if 'mix_hash' in s: assert self.hashes[code]==s['mix_hash']
            self.states[code]=combo
        assert len(set(self.hashes.values()))==3
    def begin(self,ctx):
        self.code=ctx.obs['exam']['plan']
        s=BY_CODE[self.code]
        self.late_name=s['base']
        self.phase=self.phases[self.late_name]
        e=self.phase.early
        if self.loaded.get(self.late_name)!=self.code:
            e.net.load(self.states[self.code])
            self.loaded[self.late_name]=self.code
        clear(e)
        self.variant='race' if s['race'] else 'base'
        super().begin(ctx)

def verify(u,r,arm,model_hash):
    assert all(r[k]==v for k,v in u.items())
    assert r['arm']==arm and r['model_hash']==model_hash
    assert r['exam_sha']==hashlib.sha256(str(u['seed']).encode()).hexdigest()[:12]
    s=SPECS[u['plan']]
    assert r['code']==s['code']
    assert r['late']==('aug' if arm=='aug' else s['base'])
    race=arm=='route' and s['race']
    assert r['races']==sum(e['race'] for e in r['events'])
    assert all(bool(e['race'])==(race and 4<=e['tl']<=6) for e in r['events'])
    assert sum(x>10000 for x in r['step_ms'])==r['over10']
    assert sum(x>12050 for x in r['step_ms'])==r['over_steps']
    assert len(r['actions'])==len(r['step_ms'])==r['decisions']
    b=Referee(read(D/'questions'/(u['question']+'.json')),u['seed'])
    assert b.obs()['exam']['plan']==s['code']
    for a in r['actions']:
        assert tuple(a) in list(map(tuple,b.obs()['legal']))
        b.step(a)
    assert b.finished and r['finished'] and b.battle.score==r['score']>0

def smoke(aug,mix):
    from types import SimpleNamespace
    for code in (2,4,3,4,2,3):
        mix.begin(SimpleNamespace(obs={'exam':{'plan':code}},budget=10))
        assert state_hash(mix.phase.early.net.model.state_dict())==mix.hashes[code]
        assert mix.phase.early.variant==('base' if code==3 else 'race')
        assert mix.late_name==('asp' if code==4 else 'aug')
    assert len(PANEL)==960 and len({u['seed'] for u in PANEL})==960
    for u in PANEL[:120]:
        b=Referee(read(D/'questions'/(u['question']+'.json')),18291253)
        assert b.obs()['exam']['plan']==SPECS[u['plan']]['code']
    for t in read(D/'parity-cases.json'):
        u=dict(question=t['question'],family=t['question'],seed=t['seed'],slot=t['k'],plan=t['plan'])
        r=run_one(aug,'aug',u)
        assert r['score']==t['score'] and hashlib.sha1(json.dumps(r['actions']).encode()).hexdigest()==t['moves']
        print('PARITY',t['plan'],t['question'],r['score'])
    print('PASS',mix.hashes)
    save(D/'smoke.json',dict(hashes=mix.hashes,base=BASE,late={k:z['onnx_sha256'] for k,z in PAIRS.items()}))

def main():
    initialize()
    aug=Control()
    mix=Routed()
    if '--smoke' in sys.argv:return smoke(aug,mix)
    checked=read(D/'smoke.json')
    assert all(checked['hashes'][str(k)]==v for k,v in mix.hashes.items())
    cpu=next(iter(os.sched_getaffinity(0)))
    out=D/'rows'
    print('READY',cpu,time.time())
    for i,u in enumerate(PANEL):
        done=out/f'{i:04}.done'
        if done.exists():continue
        if (D/'STOP').exists():return
        with done.with_suffix('.lock').open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:continue
            if done.exists():continue
            assert shutil.disk_usage(D).free>4e9
            paths={arm:out/f'{i:04}-{arm}.json' for arm in ARMS}
            if any(p.exists() and read(p)['worker']!=cpu for p in paths.values()):continue
            for j,arm in enumerate(order(u)):
                if (D/'STOP').exists():return
                code=SPECS[u['plan']]['code']
                mh=BASE if arm=='aug' else mix.hashes[code]
                path=paths[arm]
                if path.exists():
                    verify(u,read(path),arm,mh)
                    continue
                player=aug if arm=='aug' else mix
                start=time.time()
                r=run_one(player,'aug-route' if arm=='route' else 'aug',u)
                r.update(arm=arm,index=i,position=j,model_hash=mh,code=player.code,late=player.late_name,start=start,ts=time.time())
                verify(u,r,arm,mh)
                r['replayed']=True
                save(path,r)
                print('OK',i,arm,r['over10'],r['over_steps'],round(r['cpu'],3),round(r['wall'],3),time.strftime('%H:%M:%S'))
            done.touch()
    print('DONE',cpu,time.time())
if __name__=='__main__':main()
