"""Recompute paired scores and diagnostics from offline practice records."""
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from functools import lru_cache

import numpy as np

D = Path(__file__).resolve().parent
SEAL = '299cb0c3decfaa0fd98e8c9bddf09a33ac1861ef7cd41e51502a1da3cacd58c7'
MODEL = 'dd1675be9c549317988e017dd797e975445cca80e6d1f2ee824149c2e4deb9b2'
B = 20000
RNG_SEED = 2026121806
ARMS = ('iris','joint')

def read(name):
    return json.loads((D/name).read_text())

def sha(name):
    return hashlib.sha256((D/name).read_bytes()).hexdigest()

def csvfile(name, rows):
    with (D/name).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

@lru_cache(maxsize=1)
def archive():
    items = [json.loads(line) for line in (D/'games.jsonl').read_text().splitlines()]
    games = {(r['index'], r['mode']): r for r in items}
    assert len(games) == len(items) == 704
    return games

def inputs():
    assert sha('sealed.sha256')==SEAL
    for line in (D/'sealed.sha256').read_text().splitlines():
        h,p=line.split('  ')
        if p in ('joint.py','fresh.json','order.json','panel_check.json','PLAN.zh.md'):
            assert sha(p)==h,p
    panel=read('fresh.json')
    order=read('order.json')
    check=read('panel_check.json')
    assert sha('fresh.json')==check['panel'] and sha('order.json')==check['schedule'] and check['disjoint']
    assert len(set(u['seed'] for u in panel))==len(order)==len(panel)==352
    assert all(u['mechanic']=='full_power' and u['plan']=='Anomaly' for u in panel)
    assert Counter(Counter(u['question'] for u in panel).values())=={32:11}
    assert Counter(Counter((u['question'],o['arms'][0]) for u,o in zip(panel,order)).values())=={16:22}
    pairs=[]
    for i,(u,o) in enumerate(zip(panel,order)):
        assert o['index']==i and set(o['arms'])==set(ARMS)
        a,b=pair=[archive()[i,k] for k in ARMS]
        assert a['worker']==b['worker'] and a['worker'] in range(0,32,2)
        assert a['exam_sha']==b['exam_sha']==hashlib.sha256(str(u['seed']).encode()).hexdigest()[:12]
        for k,r in zip(ARMS,pair):
            assert r['mode']==k and r['index']==i and r['experiment_sha']==SEAL and r['code']==4
            assert r['model_hash']==MODEL and r['late']=='asp'
            assert r['finished'] and r['replayed'] and all(r[z]==v for z,v in u.items())
            assert r['score']>0 and r['cpu']>0 and r['wall']>0 and o['arms'][r['position']]==k
            assert r['decisions']==len(r['step_ms'])==len(r['actions'])
            assert r['over10']==sum(d>10000 for d in r['step_ms'])
            assert not any('joint' in e for e in r['events']) or k=='joint'
        assert pair[a['position']]['end_s'] <= pair[b['position']]['start_s']
        pairs.append((a,b))
    return pairs

def retained(t):
    """An old controller at launch has priority 1 iff it was actually inserted."""
    if not t['old'] or t['status']!='accept' or t['winner']!=1 or t['chosen']!=t['suggest']:
        return False
    name,pre,post,seen=t['old']
    if t['response'].startswith('post/'):
        post-=1
        seen=1
    elif t['response'].startswith('pre/'):
        pre-=1
    else:
        assert t['response']=='wait'
    next_state=[name,pre,post,seen] if post else None
    return t['new']==next_state and (next_state is not None or t['suggest']!=t['stock'])

def trace(a,b):
    c=Counter()
    events={e['i']:e for e in b['events']}
    details=[]
    pending=None
    launched=set()
    for i,e in sorted(events.items()):
        t=e.get('joint')
        if not t:
            continue
        tl=e['tl']
        s=t['status']
        assert t['search']==(tl not in launched) and tl in (6,5,4) and t['old']==pending
        launched.add(tl)
        pending=t['new']
        assert b['actions'][i]==t['chosen'] and t['changed']==(t['stock']!=t['chosen'])
        c['searches']+=int(t['search'])
        c[s]+=1
        c['extra']+=t['extra']
        c['recontest']+=int(t['search'] and bool(t['old']))
        c['retained']+=int(retained(t))
        c['check']+=int('check' in t)
        c['newinfo']+=int(t['fresh'])
        c['changed']+=int(t['changed'])
        post=t.get('response','').startswith('post/')
        c['post_exec']+=int(post and s=='carry')
        c['post_retained_change']+=int(post and retained(t) and t['changed'])
        c['root_change']+=int(t['search'] and t['changed'])
        c['carry_change']+=int(s=='carry' and t['changed'])
        c['post_change']+=int(post and s=='carry' and t['changed'])
        c['pre_change']+=int(not post and s=='carry' and t['changed'])
        tied=None
        if s=='accept':
            assert t['delta']>.001+.25*t['se']
            assert t['menu'][t['winner']]==[t['chosen'],pending]
            if pending:
                c['plans']+=1
                c['same_root']+=int(not t['changed'])
                bare=[j for j,(act,p) in enumerate(t['menu']) if act==t['chosen'] and p is None]
                if bare:
                    c['comparable']+=1
                    tied=t['dev'][bare[0]]==t['dev'][t['winner']]
                    c['tied']+=int(tied)
                c['plan_'+pending[0]]+=1
        details.append(dict(index=a['index'],question=a['question'],step=i+1,turn=t['turn'],tl=tl,
                            status=s,prior=t['old'][0] if t['old'] else '',fresh=int(t['fresh']),
                            response=t.get('response',''),stock=str(t['stock']),chosen=str(t['chosen']),
                            changed=int(t['changed']),retained=int(retained(t)),continuation=pending[0] if pending else '',
                            same_action_dev_tie=tied,delta=t.get('delta',''),se=t.get('se',''),
                            extra=t['extra'],ms=b['step_ms'][i]))
    first=next((i for i,(x,y) in enumerate(zip(a['actions'],b['actions'])) if x!=y),None)
    if first is None:
        assert a['actions']==b['actions'] and a['score']==b['score']
        why='same'
    else:
        t=events.get(first,{}).get('joint',{})
        if t.get('changed') and t['stock']==a['actions'][first]:
            why='search' if t['search'] else 'carry'
        else:
            why='other'
    row={k:a[k] for k in ('index','question','family','slot','seed','worker')}
    row['first_arm']='iris' if not a['position'] else 'joint'
    for k,r in zip(ARMS,(a,b)):
        for z in ('score','cpu','wall','decisions','over10','early_cut','late_cut'):
            row[k+'_'+z]=r[z]
        row[k+'_max_ms']=max(r['step_ms'])
    row.update(gain_pct=100*(b['score']/a['score']-1),log_gain=math.log(b['score']/a['score']),
               divergence=why,div_step=first+1 if first is not None else None,
               div_tl=events.get(first,{}).get('tl'),div_iris=str(a['actions'][first]) if first is not None else '',
               div_joint=str(b['actions'][first]) if first is not None else '')
    for k in 'searches check accept plans same_root comparable tied changed root_change carry_change post_change recontest retained post_retained_change extra deadline'.split():
        row[k]=c[k]
    return row,c,details

def summarize(rows):
    if not rows:
        return {'n':0}
    def vals(k):
        return np.array([r[k] for r in rows],dtype=float)
    d=vals('log_gain')
    r=dict(n=len(rows),gain=100*math.expm1(d.mean()),wins=int(sum(d>0)),ties=int(sum(d==0)),
           losses=int(sum(d<0)),loss20=int(sum(d<=math.log(.8))),win20=int(sum(d>=math.log(1.2))),
           same=int(sum(z['divergence']=='same' for z in rows)),post_games=sum(z['post_change']>0 for z in rows))
    for k in ARMS:
        s=vals(k+'_score')
        r[k]=dict(geo=math.exp(np.log(s).mean()),avg=float(s.mean()),cpu=float(vals(k+'_cpu').mean()),
                  wall=float(vals(k+'_wall').mean()),over=int(sum(vals(k+'_over10'))))
    for key in ('avg','cpu','wall'):
        r[key+'_gain']=100*(r['joint'][key]/r['iris'][key]-1)
    return r

def bootstrap(byq):
    rng=np.random.default_rng(RNG_SEED)
    # Same natural pair indices for log gain, arithmetic difference and timing ratios.
    out=np.zeros((B,6))
    qci={}
    for q,rows in sorted(byq.items()):
        assert len(rows)==32
        data=np.array([[r['log_gain'], r['joint_score']-r['iris_score'], r['iris_cpu'],
                        r['joint_cpu'], r['iris_wall'], r['joint_wall']] for r in rows],float)
        boot=data[rng.integers(0,len(rows),size=(B,len(rows)))].mean(axis=1)
        out+=boot/len(byq)
        qci[q]=list(100*np.expm1(np.quantile(boot[:,0],[.025,.975])))
    intervals=[100*np.expm1(out[:,0]),out[:,1],100*(out[:,3]/out[:,2]-1),100*(out[:,5]/out[:,4]-1)]
    return {k:list(np.percentile(x,[2.5,97.5])) for k,x in zip(('gain','points','cpu','wall'),intervals)},qci

def sensitivity_ci(rows):
    # Conditional on the realised retained counts, preserve the observed weights.
    rng=np.random.default_rng(RNG_SEED+1)
    out=np.zeros(B)
    for q in sorted({r['question'] for r in rows}):
        z=np.array([r['log_gain'] for r in rows if r['question']==q])
        out+=rng.choice(z,size=(B,len(z))).sum(axis=1)
    return list(100*np.expm1(np.quantile(out/len(rows),[.025,.975])))

def analyse():
    pairs=inputs()
    rows=[];log=[];cnt=Counter()
    for a,b in pairs:
        row,c,detail=trace(a,b)
        rows.append(row)
        cnt.update(c)
        log.extend(detail)
    byq=defaultdict(list)
    for row in rows:
        byq[row['question']].append(row)
    data=dict(total=summarize(rows),counts=dict(cnt),divergence=dict(Counter(r['divergence'] for r in rows)),
              by_question={q:summarize(v) for q,v in sorted(byq.items())},seal=SEAL,bootstrap_n=B,rng_seed=RNG_SEED)
    data['sensitivity']={
        'no_other':summarize([r for r in rows if r['divergence']!='other']),
        'no_soft':summarize([r for r in rows if all(not r[k+'_'+z] for z in ('early_cut','late_cut') for k in ARMS) and not r['deadline']]),
        'first_iris':summarize([r for r in rows if r['first_arm']=='iris']),
        'first_joint':summarize([r for r in rows if r['first_arm']=='joint']),
        'omit_one':{q:summarize([r for r in rows if r['question']!=q])['gain'] for q in byq if len(byq)>1},
        'grouped_first':{v:summarize([r for r in rows if r['divergence']==v]) for v in ('search','carry','other','same')},
    }
    data['timing']={}
    for idx,k in enumerate(ARMS):
        xs=[p[idx] for p in pairs]
        ms=[v for r in xs for v in r['step_ms']]
        data['timing'][k]=dict(steps=len(ms),median=float(np.median(ms)),p95=float(np.percentile(ms,95)),
                              longest=max(ms),cpu_total=sum(r['cpu'] for r in xs),wall_total=sum(r['wall'] for r in xs),
                              **{f:sum(r[f] for r in xs) for f in ['over10','over_steps','early_cut','late_cut','race_cap']})
    data['interventions']={f:sum(bool(r[f]) for r in rows) for f in ('changed','root_change','carry_change','post_change','post_retained_change','plans','retained','deadline')}
    data['elapsed_s']=max(x['end_s'] for p in pairs for x in p)-min(x['start_s'] for p in pairs for x in p)
    data['ci'],data['qci']=bootstrap(byq)
    data['sensitivity']['no_other']['ci']=sensitivity_ci([r for r in rows if r['divergence']!='other'])
    data['sensitivity']['no_soft']['ci']=sensitivity_ci([r for r in rows if not any(r[k+'_'+f] for k in ARMS for f in ('early_cut','late_cut')) and not r['deadline']])
    csvfile('deals.csv',rows)
    csvfile('decisions.csv',log)
    (D/'results.json').write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
    return data

if __name__=='__main__':
    if not __debug__: raise SystemExit('Enable assertions to verify the archive.')
    data=analyse()
    print(json.dumps({k:v for k,v in data.items() if k not in ('sensitivity','qci','by_question')},indent=1))
