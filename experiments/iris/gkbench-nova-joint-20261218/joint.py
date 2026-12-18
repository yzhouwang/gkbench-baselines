"""Nova. Joint search of an initial move and a small public finite-state controller."""
import sys, time, math, types, hashlib, copy, statistics, json
from pathlib import Path
from collections import Counter,defaultdict
from typing import NamedTuple
ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/'gkbench-iris-full64-20261218'
sys.path.insert(0,str(OLD))
from player import Player,GATE,C,W,HASHES,D,init,warm,torch,dynamic,read,save,run_one,Referee,PREV
from burst import BlockRunner
from rls.grouped_rollout import GroupedRunner

PROGRAMS=('chain','charge','refill','finish','reserve','tempo')
TAGS={'extra':'playable_value_add','draw':'card_draw','score':'lesson','charge':'full_power'}
N=8
STOP=8.60
def signature(hand):
    return tuple((h['id'],int(h['u'])) for h in hand)
class Plan(NamedTuple):
    name:str
    pre:int
    post:int
    seen:bool
    turn:int
    expected:tuple
def remember(o,action,name,pre=2,post=2,seen=False):
    hand=list(signature(o['hand']))
    if action[0]=='play':hand.pop(action[1])
    return Plan(name,pre,post,seen,int(o['exam']['turn']),tuple(hand))
def revealed(o,plan):
    return (int(o['exam']['turn'])!=plan.turn or
            bool(Counter(signature(o['hand']))-Counter(plan.expected)))
def tags(o,a):
    if a[0]!='play':return {a[0]}
    from uinet import engine
    h=o['hand'][a[1]]
    card=engine.master().cards.get((h['id'],int(h['u'])),{})
    groups=card.get('effectGroupIds') or ()
    keys={k for k,v in TAGS.items() if 'effect_group-visible-exam_'+v+'-000' in groups}
    if (card.get('category') or {}).get('number')==2:keys.add('setup')
    return keys
def respond(o,acts,logits,default,plan):
    """Choose again from the visible hand. Never replay training slot numbers."""
    if not plan or C.turns_left(o)<=3:return default,None,'free'
    seen=plan.seen or revealed(o,plan)
    before,after=plan.pre,plan.post
    if not seen and not before:
        return default,remember(o,default,plan.name,0,after,False),'wait'
    if seen:after-=1
    else:before-=1
    powered=o.get('stance',[None])[0]=='FullPower'
    spare=o['num']['playable']>1
    # Modes are contingent: the priority order is recomputed after each draw.
    if plan.name=='chain':
        prefs=('score','extra','charge') if powered and (seen or spare) else ('extra','draw','score')
    elif plan.name=='charge':
        prefs=('score','extra','draw') if powered else ('charge','extra','setup')
    elif plan.name=='refill':
        prefs=('draw','extra','drink') if not seen else (('score','extra','charge') if powered else ('extra','charge','score'))
    elif plan.name=='reserve':
        prefs=('score','extra','charge') if seen or powered else ('drink','setup','extra')
    elif plan.name=='tempo':
        prefs=('extra','drink','score') if not spare else ('score','draw','charge')
    else:
        prefs=('score','extra','charge') if powered or seen else ('extra','charge','score')
    ranked=sorted(range(len(acts)),key=lambda j:(-float(logits[j]),tuple(acts[j])))
    chosen=default; kind='default'
    # A bounded change of prior avoids forcing an unsupported card on every
    # step. Drink/tempo modes can also select a resource outside the top five.
    gap=8. if plan.name in ('tempo','reserve') else 6.
    options=[(j,tags(o,acts[j])) for j in ranked if float(logits[j])>=float(logits[ranked[0]])-gap]
    for feature in prefs:
        match=next((j for j,k in options if feature in k),None)
        if match is not None:
            chosen=acts[match];kind=feature
            break
    nxt=remember(o,chosen,plan.name,before,after,seen) if after else None
    return chosen,nxt,('post/' if seen else 'pre/')+kind

class Timeout(Exception):pass
class Invalid(Exception):pass
def guard(deadline):
    if time.monotonic()>deadline:raise Timeout
def block(e,b,o,menu,domain,deadline):
    """Run fixed (first action, controller) pairs on the same 8 fresh worlds.
    Share simulation up to actual action divergence. A controller is never chosen per world.
    """
    guard(deadline)
    run=BlockRunner(e.burst.net,48)
    run.deadline=deadline
    ws=C.worlds(b,o,'nova-joint-v1/'+domain,N)
    roots=defaultdict(list)
    for j,(a,plan) in enumerate(menu):roots[a].append((j,plan))
    paths=[(C.Line(b,w.clone(),a),idx,members) for a,members in roots.items() for idx,w in enumerate(ws)]
    outputs=[[None]*N for _ in menu]
    leaves=[];splits=0;responses=0
    for depth in range(55):
        guard(deadline)
        if not paths:break
        need=[];obslist=[]
        for line,i,members in paths:
            if line.bad:raise Invalid
            if line.done or not any(p for _,p in members):
                leaves.append((line,i,members));continue
            parts=run._ask([line])
            if line.bad:raise Invalid
            if not parts or C.turns_left(parts[0][2])<=3:
                leaves.append((line,i,members));continue
            _,acts,obs=parts[0]
            need.append((line,i,members,acts,obs))
            obslist.append(obs)
        if not need:break
        guard(deadline)
        logits,_=run.forward(obslist)
        paths=[]
        for (line,i,members,acts,obs),row in zip(need,logits):
            guard(deadline)
            base=acts[C.G.greedy_index(row,acts)]
            groups=defaultdict(list)
            for j,plan in members:
                a,follow,reason=respond(obs,acts,row,base,plan)
                responses+=int(reason.startswith('post/'))
                groups[a].append((j,follow))
            splits+=len(groups)-1
            for ix,(a,children) in enumerate(groups.items()):
                # Mutate the parent last, after copying siblings from its original state.
                nextline=line
                if ix+1<len(groups):
                    nextline=copy.copy(line);nextline.x=line.x.clone()
                nextline.step(a)
                paths.append((nextline,i,children))
    else:raise Invalid
    guard(deadline)
    GroupedRunner.to_end(run,[l for l,_,_ in leaves])
    if run.cut:raise Timeout
    guard(deadline)
    for line,i,members in leaves:
        if line.bad or line.over or not line.x.finished:raise Invalid
        for j,_ in members:
            assert outputs[j][i] is None
            outputs[j][i]=int(line.x.score)
    assert all(None not in row for row in outputs)
    return outputs,dict(lines=len(leaves),splits=splits,post=responses,evals=run.evals,misses=run.misses)
def evidence(row,baseline):
    delta=[C.log_score(x)-C.log_score(y) for x,y in zip(row,baseline)]
    return statistics.fmean(delta),statistics.stdev(delta)/math.sqrt(len(delta))
def code(p):
    return None if p is None else [p.name,p.pre,p.post,int(p.seen)]
def joint_decide(self,b,legal,obs,tl):
    start=time.monotonic();deadline=start+STOP
    base,meta=dynamic(self,b,legal,obs,tl)
    first=self.burst.first
    open_search=tl not in self.launched
    self.launched.add(tl)
    old=self.carry
    if not open_search and not old:return base,meta
    trace=dict(stock=base,stock_pick=meta['pick'],old=code(old),search=open_search,
               fresh=bool(old and revealed(obs,old)),screen=C.screen_hash(obs),turn=int(obs['exam']['turn']))
    first['joint']=trace
    choice=(base,None)
    extra_start=time.monotonic()
    ranked=None
    try:
        guard(deadline)
        idx,prior,_=C.root_policy(self.net,obs,legal,self.cfg.logit_scale)
        ranked=[legal[j] for j in idx]
        assert ranked[meta['pick']]==base
        raw=[math.log(max(float(v),1e-30)) for v in prior]
        carry,nextplan,reason=respond(obs,legal,raw,base,old)
        trace.update(response=reason,suggest=carry)
        if not open_search:
            choice=(carry,nextplan);trace['status']='carry'
        elif not first['first_full']:
            trace['status']='missing'
        else:
            width=first['first_width'];s=self.burst.scores
            assert len(s)==N*width
            other=max((k for k in range(width) if k!=meta['pick']),key=lambda k:sum(C.log_score(v) for v in s[N*k:N*(k+1)]))
            actions=[base,ranked[other]]
            menu=[(base,None)]
            if old and (carry,nextplan) not in menu:menu.append((carry,nextplan))
            for a in actions:
                for name in PROGRAMS:
                    option=(a,remember(obs,a,name))
                    if option not in menu:menu.append(option)
            if (ranked[other],None) not in menu:menu.append((ranked[other],None))
            trace.update(menu=[[a,code(p)] for a,p in menu],other=other)
            scores,tele=block(self,b,obs,menu,'build',deadline)
            stats=[evidence(row,scores[0]) for row in scores]
            # The complete stock pair wins ties. The independent block never
            # contributes to nomination and we only confirm one challenger.
            j=max(range(len(menu)),key=lambda k:stats[k][0]-.20*stats[k][1])
            trace.update(build=tele,dev=stats,winner=j)
            if j==0:trace['status']='baseline'
            else:
                pair,chk=block(self,b,obs,[menu[0],menu[j]],'check',deadline)
                d,se=evidence(pair[1],pair[0])
                trace.update(check=chk,delta=d,se=se)
                if d>.001+.25*se:
                    choice=menu[j];trace['status']='accept'
                else:trace['status']='reject'
        guard(deadline)
    except (Timeout,Invalid) as ex:
        trace['status']='deadline' if isinstance(ex,Timeout) else 'invalid'
        choice=(base,None)
    a,self.carry=choice
    trace.update(chosen=a,new=code(self.carry),changed=(a!=base),extra=time.monotonic()-extra_start)
    assert a in legal
    if a!=base:
        self.n_applied+=int(a!=ranked[0])-int(bool(meta['pick']))
        meta.update(sw=int(a!=ranked[0]),ap=int(a!=ranked[0]))
    return a,meta

class Joint(Player):
    def __init__(self):
        super().__init__('gate',GATE)
        self.experiment='iris'
    def begin(self,ctx):
        super().begin(ctx)
        assert not hasattr(ctx,'seed') and ctx.budget==10.
        e=self.phase.early
        e.carry=None;e.launched=set()
        e.race_decide=types.MethodType(joint_decide,e)
    def decide(self,ctx):
        if C.turns_left(ctx.obs)<=3:self.phase.early.carry=None
        return super().decide(ctx)

def models():
    init()
    assert W.sha(D/'model.json')=='f228d9950e55e2e5300ac6daaf959e1ac2e5dfa5be6b18a407142ae1c22826ab'
    result={'iris':Player('gate',GATE),'joint':Joint()}
    for m in result.values():
        m.experiment='iris'
        warm(m)
        assert not m.privileged and not getattr(m,'sees_seed',False)
        assert all(m.hashes[int(k)]==h for k,h in HASHES.items())
    torch.cuda.synchronize()
    return result
