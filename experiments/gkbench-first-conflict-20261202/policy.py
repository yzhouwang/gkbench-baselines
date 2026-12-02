"""Compare two backup orders at each history's first conflict in the published FanBudget."""
from collections import Counter, defaultdict
import math
from pathlib import Path
import sys
import time

RELEASE=Path(__file__).resolve().parents[1]/'gkbench-baselines-release/algorithms'
sys.path.insert(0,str(RELEASE))
from ghl_fan_budget import (FanBudget, WorldSearch, Decision, _check, _Expired, canonical_world,
                            decision_seed, make_worlds, rule_scores, EARLY_STOP_DOMAIN_2, REMAINDER_DOMAIN)
from ghl_public_history_p3 import native_line, _round_search

class MeasuredCall:
    """Use the frozen native and fallback implementation while retaining the native work counters."""
    def __init__(self,worker):
        self.worker=worker
        self.stats=None

    def policy_search(self,*args,**kwargs):
        route,self.stats=self.worker.policy_search(*args,**kwargs)
        return route,self.stats

def measured_line(worker,line,prior):
    call=MeasuredCall(worker)
    path,score,fallback=native_line(call,line,prior)
    return path,score,fallback,call.stats

class BackupSearch(WorldSearch):
    def _chunk(self,lines):
        pending=[]
        for line in lines:
            if line.session.finished:
                line.score=int(line.session.state.score)
                continue
            drinks=tuple(line.session.drinks)
            if drinks not in self.rounds:
                self.rounds[drinks]=_round_search(self.native,line.session,self.prior)
            pending.append((line,self.pool.submit(measured_line,self.rounds[drinks],line,self.prior)))
        self.stats['native_searches']+=len(pending)
        for line,task in pending:
            line.path,line.score,fallback,stats=task.result()
            self.stats['search_fallbacks']+=fallback
            self.stats['native_expansions']+=stats['expansions']
            self.stats['native_rollouts']+=stats['rollouts']
            self.stats['native_elapsed_seconds_sum']+=stats['elapsed_seconds']
            self.stats['native_prep_seconds_sum']+=stats['prep_seconds']
            self.stats['fallback_steps']+=len(line.path) if fallback else 0

    def complete(self,lines):
        # Same deadline checks and native batching as the released _TimedSearch.complete.
        _check(self.deadline)
        if self.deadline is None or self.deadline-time.monotonic()>1.:
            self._chunk(lines)
        else:
            for i in range(0,len(lines),self.threads):
                _check(self.deadline)
                self._chunk(lines[i:i+self.threads])
        _check(self.deadline)

    def after(self,lines,action,*,clone):
        self.stats['public_steps']+=len(lines)
        return super().after(lines,action,clone=clone)

    def first(self,lines,results,shadow,repair,depth=0):
        """Shadow always follows the raw-score winner; both vectors share actual proposal calls."""
        _check(self.deadline)
        if depth>256:raise ValueError('Nonterminating first-conflict search')
        if len(lines)==1 or all(x.path==lines[0].path for x in lines[1:]):
            for x in lines:results[x.world]=shadow[x.world]=x.score
            return
        groups=defaultdict(list)
        for x in lines:
            if x.session.finished:results[x.world]=shadow[x.world]=x.score
            else:groups[self.screen(x)].append(x)
        for group in groups.values():
            if len(group)==1 or all(x.path==group[0].path for x in group[1:]):
                for x in group:results[x.world]=shadow[x.world]=x.score
                continue
            counts=Counter(x.path[0] for x in group)
            self.stats['shared_decisions']+=1
            self.stats['max_shared_depth']=max(self.stats['max_shared_depth'],depth+1)
            if len(counts)==1:
                self.first(self.after(group,group[0].path[0],clone=False),results,shadow,repair,depth+1)
                continue
            self.stats['conflicting_decisions']+=1
            self.stats['first_conflicts']+=1
            candidates=sorted(sorted(counts,key=lambda a:(-counts[a],a))[:2])
            options={a:self.after(group,a,clone=True) for a in candidates}
            raw=max(candidates,key=lambda a:sum(x.score for x in options[a]))
            # Finish the ordinary winner first. At every deeper conflict the inherited
            # collector still selects by uncoordinated proposal score before repairing.
            ids=[x.world for x in group]
            best=raw
            raw_result=[None]*len(results)
            self.collect(options[raw],raw_result,False,depth+1)
            best_result=raw_result
            if repair:
                other=next(a for a in candidates if a!=raw)
                other_result=[None]*len(results)
                self.collect(options[other],other_result,False,depth+1)
                raw_total=sum(raw_result[i] for i in ids)
                other_total=sum(other_result[i] for i in ids)
                if other_total>raw_total or (other_total==raw_total and other<raw):
                    best,best_result=other,other_result
                self.stats['completed_first_comparisons']+=1
                self.stats['first_flips']+=int(best!=raw)
                self.stats['first_strict_flips']+=int(other_total>raw_total)
            for i in ids:
                if results[i] is not None or shadow[i] is not None:raise ValueError('Repeated world')
                results[i],shadow[i]=best_result[i],raw_result[i]

def run_batch(world,legal,roots,threads,deadline,count,seed,repair,record):
    _search=None
    values={}; shadows={}; stats=Counter()
    try:
        _check(deadline)
        base=canonical_world(world.clone(),seed)
        if sorted(map(tuple,base.legal_actions()))!=sorted(legal):raise ValueError('Masked actions differ')
        samples=make_worlds(base,seed,'reverse',count=count)
        _search=BackupSearch(threads,count,deadline)
        for a in sorted(roots):
            _check(deadline)
            vals=[None]*count; old=[None]*count
            _search.first(_search.after(samples,a,clone=True),vals,old,repair)
            _check(deadline)
            if any(v is None or v<0 for v in vals+old):raise ValueError('Incomplete candidate')
            values[a],shadows[a]=tuple(vals),tuple(old)
            record(values)
    except _Expired:
        stats['cutoff']=1
    if _search is not None:stats.update(_search.stats)
    return values,shadows,stats

class BaseFan(FanBudget):
    name='fan-published-backup-control'
    title='原协调顺序 / Original backup order'
    repair=False

    def decide(self,ctx):
        legal=list(map(tuple,ctx.obs['legal']))
        if len(legal)==1:return Decision(legal[0],dict(forced=True,native_searches=0,world_actions=0,native_expansions=0))
        menu,p=self.propose(ctx.obs,legal)
        neff=math.exp(-sum(v*math.log(v) for v in p.values() if v>0))
        logits={a:math.log(max(v,1e-30)) for a,v in p.items()}
        available=self.bank+32
        choice=old_choice=menu[0]
        record=getattr(ctx,'record_incumbent',None)
        if record:record(choice)
        deadline=getattr(ctx,'deadline',None)
        if deadline is None and getattr(ctx,'budget',0)>0:deadline=time.monotonic()+ctx.budget
        if deadline is not None:deadline-=.12
        world=ctx.worlds(1)[0];seed=decision_seed(ctx.obs)
        totals={}; shadow={}; work=Counter()
        meta=dict(initial_credit=self.bank,neff=neff,world_actions=0,cutoff=0,early_stop=0,
                  sampling_mode=self.mode,estimator_mode=self.estimator_mode)
        blocks=0;old_gate_matches=True
        def evaluate(roots,w,subseed,regularize=False):
            nonlocal blocks,choice,old_choice
            def rank(allvals):
                if regularize:
                    n=len(next(iter(allvals.values())))
                    scales=dict(self.weights)
                    noise=scales['batch_noise_variance']*16/n
                    scales['lambda']=scales['tau2']/(scales['tau2']+noise)
                    scores=rule_scores(allvals,logits,'eb',scales)
                else:scores={a:sum(v) for a,v in allvals.items()}
                return min(scores,key=lambda a:(-scores[a],a))
            def incumbent(vectors):
                nonlocal choice
                if len(vectors)!=len(roots):return
                allvals={a:totals.get(a,())+v for a,v in vectors.items()}
                if len({len(v) for v in allvals.values()})!=1:return
                choice=rank(allvals)
                if record:record(choice)
            values,old,stats=run_batch(world,legal,roots,self.threads,deadline,w,subseed,self.repair,incumbent)
            blocks+=1;work.update(stats)
            meta['cutoff']|=int(bool(stats['cutoff']))
            meta['world_actions']+=len(roots)*w
            for a,v in values.items():
                totals[a]=totals.get(a,())+v
                shadow[a]=shadow.get(a,())+old[a]
            if len(old)==len(roots) and len({len(v) for v in shadow.values()})==1:old_choice=rank(shadow)
            if len(values)==len(roots):work['completed_root_batches']+=1
            return values,old
        if neff<1.25:
            roots=menu[:2]; evidence=[]; old_evidence=[]
            for domain in (0,EARLY_STOP_DOMAIN_2):
                values,old=evaluate(roots,4,seed^domain)
                if len(values)==2:
                    for batch,margins in ((values,evidence),(old,old_evidence)):
                        x,y=(sum(batch[a]) for a in roots)
                        margins.append((x-y)/max(x,y,1))
                if meta['cutoff']:break
            stop=len(evidence)==2 and min(evidence)>.02
            old_gate_matches=(stop==(len(old_evidence)==2 and min(old_evidence)>.02))
            if stop:meta['early_stop']=1
            elif not meta['cutoff']:evaluate(roots,8,seed^REMAINDER_DOMAIN)
            meta.update(allocation='screen',sampled_worlds=len(totals.get(roots[0],())),pilot_margins=evidence)
        else:
            rich=neff>2.5 and available>=24*len(menu)
            roots=menu if rich else menu[:2]
            want=min(32,available//len(roots))
            w=(32 if want>=32 else 24) if rich else 16
            evaluate(roots,w,seed,regularize=rich)
            meta.update(allocation='expanded' if rich else 'ordinary',sampled_worlds=w)
        self.bank=available-meta['world_actions'];assert self.bank>=0
        work.pop('cutoff',None)
        meta.update(work)
        for k in ('native_searches','native_expansions','native_rollouts','first_conflicts','completed_first_comparisons','first_flips','completed_root_batches'):
            meta.setdefault(k,0)
        meta.update(final_credit=self.bank,width=len(roots),blocks=blocks,selected_roots=len(roots),
                    completed_roots=len(totals),root_values=[(a,sum(v)) for a,v in totals.items()],
                    shadow_root_values=[(a,sum(v)) for a,v in shadow.items()],shadow_action=old_choice,
                    shadow_root_changed=choice!=old_choice,shadow_gate_matches=old_gate_matches,
                    shadow_comparable=old_gate_matches and not meta['cutoff'])
        return Decision(choice,meta)

class FirstConflictFan(BaseFan):
    name='fan-first-conflict-backup'
    title='首冲突协调后择优 / Reconcile before choosing at the first conflict'
    repair=True
