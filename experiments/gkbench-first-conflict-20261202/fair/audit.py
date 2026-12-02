"""Select first action divergences and judge both interventions with the released public FanBudget."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, wait, FIRST_COMPLETED
from functools import lru_cache
import argparse
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path
import random
import sys
import time

HERE=Path(__file__).resolve().parent
WORK=HERE.parents[1]
MATCH=HERE.parent/'match'
ORIG=WORK/'gkbench-six-20261201/fairjudge'
RELEASE=WORK/'gkbench-baselines-release/algorithms'
sys.path[:0]=[str(ORIG),str(RELEASE),str(WORK/'gkbench-p3-full-20261201')]
import fairjudge as fj
import order_audit

def read(p):return json.loads(p.read_bytes())
def write(p,d):
    p.parent.mkdir(exist_ok=True,parents=True)
    tmp=p.with_suffix(f'.{os.getpid()}.tmp')
    tmp.write_text(json.dumps(d,ensure_ascii=False,indent=1)+'\n')
    tmp.replace(p)

PLAN=read(HERE/'plan.json')
if fj.sha(MATCH/'panel.json')!=PLAN['panel_sha']:raise ValueError('Match panel changed.')
QS={q['id']:q for q in read(MATCH/'panel.json')['questions']}
DECK_DOMAIN=PLAN['domain']
META=('initial_credit','final_credit','width','sampled_worlds')
def game_path(arm,q,slot):return MATCH/'receipts/wall'/arm/q/f'{slot}.json'

@lru_cache(maxsize=48)
def classify(q,slot):
    b,f=(read(game_path(a,q,slot)) for a in ('base','first'))
    assert b['id']==f['id']==q and b['seed']==f['seed']==QS[q]['seeds'][slot] and b['finished'] and f['finished']
    interrupted=False
    for t,(a,c) in enumerate(zip(b['moves'],f['moves'])):
        m,n=a['metrics'],c['metrics']
        interrupted|=any(v.get('hard_timeout') or v.get('cutoff') for v in (m,n))
        if a['action']==c['action']:continue
        issues=[]
        if interrupted:issues.append('previous_or_current_cutoff')
        for k in META:
            if m.get(k) is None or m.get(k)!=n.get(k):issues.append(k)
        for v in (m,n):
            if v.get('completed_roots')!=v.get('width'):issues.append('incomplete_menu')
        rm=lambda v:sorted(tuple(x[0]) for x in v.get('root_values',[]))
        if rm(m)!=rm(n):issues.append('root_menu')
        return dict(id=q,family=QS[q]['family'],specialty=QS[q]['specialty'],slot=slot,turn=t,
                    base=a['action'],first=c['action'],bank=m.get('final_credit'),banks={k:[m.get(k),n.get(k)] for k in META},
                    eligible=not issues,status='excluded' if issues else 'eligible',issues=sorted(set(issues)),key=f'{q}.{slot}.t{t}',
                    fingerprints={a:fj.sha(game_path(a,q,slot)) for a in ('base','first')})
    assert len(b['moves'])==len(f['moves']) and b['score']==f['score']
    return dict(id=q,slot=slot,status='identical',eligible=False)

def selection():
    audit=[];picked=[];potential_before=0;ready=True
    for q in PLAN['order']:
        case=None;family_pending=False
        for slot in (0,1):
            if not all(game_path(a,q,slot).exists() for a in ('base','first')):
                audit.append(dict(id=q,slot=slot,status='pending'))
                if case is None:family_pending=True
                continue
            d=classify(q,slot)
            audit.append(d)
            if case is None and not family_pending and d['eligible']:case=d
        if family_pending and case is None:
            potential_before+=1; ready=False
        if case:
            # A missing earlier family can consume one place; never score a case it might displace.
            if potential_before<PLAN['max_families']:picked.append(case)
            potential_before+=1
    return picked,audit,ready

def setup():
    if 'fan' in fj._G:return
    from gkbench import engine
    engine.setup()
    assert engine.provenance()['rules_version']==67
    from npc_runtime import install
    install()
    from ghl_fan_budget import FanBudget
    frozen=read(HERE/'freeze.json')
    for rel,h in frozen['files'].items():
        if fj.sha(WORK/rel)!=h:raise RuntimeError('Source drift: '+rel)
    kernel=fj.sha(Path(engine.native()[0].lib._name).resolve())
    assert kernel==frozen['kernel']
    fj._G.update(fan=FanBudget(threads=1),threads=1,kernel=kernel)

@lru_cache(maxsize=8)
def build(q,slot,t):
    p=game_path('base',q,slot)
    rec=read(p);ref=fj.rebuild(rec,t);key=f'{q}.{slot}.t{t}'
    assert fj.sha(fj.QUESTIONS/(q+'.json'))==QS[q]['sha256']
    src=order_audit.audit_game(str(p),{t},DECK_DOMAIN+':order:'+key)[t]
    pins=[(x['number'],x['end']) for x in src['cards'] if x['pinned']]
    if fj._PINS is None:fj._PINS={}
    fj._PINS[key]=pins
    return rec,ref,src

def test_true(c):
    rec,ref,flags=build(c['id'],c['slot'],c['turn'])
    r=fj.as_true_game(ref,ref.battle.session.clone())
    out=fj.continue_game(r,rec,c['base'],c['bank'],full_trace=True)
    future=rec['moves'][c['turn']+1:]
    trace=[fj._trace_entry(c['turn']+1+i,s['action'],s['metrics']) for i,s in enumerate(future) if not s['metrics'].get('forced')]
    interrupted=any(m['metrics'].get('cutoff') or m['metrics'].get('hard_timeout') for m in future)
    checks=dict(score=out['score']==rec['score'],actions=out['moves']==[m['action'] for m in future],roots_and_bank=out['trace']==trace)
    if not all(checks.values()) and not interrupted:raise ValueError(f'True-deal FanBudget did not reproduce {c["key"]}: {checks}')
    return dict(key=c['key'],checks=checks,baseline_interrupted_later=interrupted,order=flags)

def unit(c,j):
    setup()
    target=out_path(c,j)
    if target.exists():return
    if j<0:out=test_true(c)
    else:
        rec,ref,flags=build(c['id'],c['slot'],c['turn'])
        order=('base','first') if j%2==0 else ('first','base')
        pair={};hs=[]
        for arm in order:
            # Construct a fresh copy twice to force identical starting state without shared mutations.
            r=fj.sampled_deck(ref,c['key'],j,DECK_DOMAIN)
            hs.append(fj.deck_hash(r))
            pair[arm]=fj.continue_game(r,rec,c[arm],c['bank'])
        assert hs[0]==hs[1]
        out=dict(key=c['key'],j=j,deck_hash=hs[0],kernel=fj._G['kernel'],threads=1,
                 bank=c['bank'],order=order,base=pair['base'],first=pair['first'])
    write(target,out)
    return c['key'],j

def out_path(c,j):
    return HERE/'rows'/c['key']/('true.json' if j<0 else f'deck-{j}.json')

def run(args):
    cutoff=min(PLAN['cutoff_epoch'],time.time()+args.minutes*60)
    done_keys=set();submitted=set();pending={}
    with ProcessPoolExecutor(max_workers=args.workers,mp_context=mp.get_context('spawn')) as pool:
        while time.time()<cutoff:
            cases,audit,ready=selection()
            write(HERE/'state.json',dict(selected=cases,screening=audit,complete=ready))
            wave1=ready and all(out_path(c,j).exists() for c in cases for j in range(-1,PLAN['worlds_primary']))
            bound=PLAN['worlds_expanded'] if wave1 else PLAN['worlds_primary']
            work=[(c,j) for j in range(-1,bound) for c in cases if not out_path(c,j).exists()]
            for c,j in work:
                k=(c['key'],j)
                if k not in submitted and len(pending)<args.workers:
                    pending[pool.submit(unit,c,j)]=k;submitted.add(k)
            if pending:
                completed,_=wait(pending,timeout=2,return_when=FIRST_COMPLETED)
                for f in completed:
                    k=pending.pop(f);f.result();done_keys.add(k)
                    print('complete',*k,'time',time.strftime('%T'),flush=True)
            elif ready and wave1 and not work:break
            else:time.sleep(2)
    cases,audit,ready=selection()
    write(HERE/'state.json',dict(selected=cases,screening=audit,complete=ready))
    print('completed',len(done_keys),'tasks; cases',len(cases),'selection_closed',ready,flush=True)

def freeze():
    import subprocess
    repo=RELEASE.parent
    paths=[HERE/'audit.py',HERE/'local.sh',HERE/'plan.json',ORIG/'fairjudge.py',ORIG/'order_audit.py',
           WORK/'gkbench-p3-full-20261201/npc_runtime.py']
    for name in ('ghl_p3.py','ghl_fan_budget.py','ghl_fan_weights.json','ghl_public_history_p3.py','ghl_neural_top_two.py','ghl_uinet_prior.py'):
        p=RELEASE/name
        digest=hashlib.sha256(subprocess.check_output(['git','show',f'36c111ff452be8307806d17440698fe3d2ae5645:algorithms/{name}'],cwd=repo)).hexdigest()
        assert fj.sha(p)==digest
        paths.append(p)
    doc=dict(kernel=fj.sha(Path(os.environ['GKMSCLIGPU_LIB'])),files={str(p.relative_to(WORK)):fj.sha(p) for p in paths})
    target=HERE/'freeze.json'
    if target.exists():assert read(target)==doc
    else:write(target,doc)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--workers',type=int,default=3,choices=range(1,5));p.add_argument('--minutes',type=float,default=50)
    p.add_argument('--smoke',action='store_true')
    args=p.parse_args()
    freeze()
    if args.smoke:
        setup()
        print('published class',type(fj._G['fan']).__name__, 'rules 67',fj._G['kernel'],flush=True)
    else:run(args)
