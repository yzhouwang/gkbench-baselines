"""Reproduce one decision in the frozen lin_greedy practice archive; no gameplay."""
from pathlib import Path
import statistics, sys, hashlib, json, math
root=Path(__file__).resolve().parents[4]
gate=root/'gkbench-racing-gate-20261214'
iris=root/'gkbench-starmine-x-iris-20261216'
load=lambda path: json.loads(path.read_bytes())
receipt=load(iris/'sources.json')
for file,h in receipt.items():
    if file.split('/')[-1] in ('agent.py','features.py','model.json','phase.py','race.py','burst.py','slplay.py','racing32.py','worker.py'):
        assert hashlib.sha256((root/file).read_bytes()).hexdigest()==h, file
sys.path.insert(0,str(gate))
from features import inputs,predict
m=load(gate/'model.json')
trace=load(gate/'out/0002-gate.json')
e=next(t for t in trace['events'] if t["i"]==17)
assert trace['question']=='AS-357NNR8Y' and trace['plan']=='Sense' and trace['slot']==0
assert e['tl']==5 and e['proposal']==3 and e['first_width']==5 and e['first_full'] and e['worlds']==8
assert trace['actions'][17]==e['root_moves'][0] and e['pick']==0
x=inputs(e,2)
assert abs(predict(m,x)-e['prediction'])<1e-12
f=list(x)
groups=[f[0:9],f[9:13],f[13:17],f[17:23],f[23:47]]
assert len(f)==len(m['coef'])==47
terms={k:b*min(4,max(-4,(x[k]-m['mean'][k])/m['sd'][k])) for k,b in m['coef'].items()}
values=[m['intercept']]+[math.fsum(terms[k] for k in g) for g in groups]
assert abs(sum(values)-e['prediction'])<1e-12
log=lambda s:math.log(max(s,100))
logs=[list(map(log,e['scores8'][i:i+8])) for i in range(0,40,8)]
rows=[]
for j,row in enumerate(logs):
    diffs=[a-b for a,b in zip(row,logs[0])]
    drop=[a-b for a,b in zip(logs[3],row)]
    if j!=3: assert statistics.fmean(drop)>statistics.stdev(drop)/math.sqrt(8)
    rows.append(dict(delta=diffs,move=e['root_moves'][j],prior=e['prior'][j],mean=statistics.fmean(diffs),se=statistics.stdev(diffs)/math.sqrt(8)))
assert sum(d>0 for d in rows[3]['delta'])==5
assert m['unique']==1637 and m['families']==89 and m['penalty']==.15
r=dict(rows=rows,effects=values,grouping=groups,g=e['prediction'],trace='0002-gate / i=17',hash=receipt[gate.name+'/model.json'])
(Path(sys.argv[1]) if len(sys.argv) == 2 else Path(__file__).with_name('example.json')).write_text(json.dumps(r,indent=2))
print(values,r['g'])
# Rebuild the data and refit in memory, with no mutation to any experiment.
import numpy as np, importlib.util
def module_at(name,f):
    spec=importlib.util.spec_from_file_location(name,f)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
for p,h in receipt.items():
    assert hashlib.sha256((root/p).read_bytes()).hexdigest()==h,p
print('source hashes',len(receipt))
all_pairs={}
archive=set()
for row in (gate/'labels.jsonl').read_text().splitlines():
    line=json.loads(row)
    archive.add(line['seed'])
    for t in line['examples']:
        j=t['proposal']
        a,b=t['validation']
        assert len(a)==len(b)==16
        y=statistics.fmean(log(u)-log(v) for u,v in zip(b,a))
        assert math.isclose(t['validation_log_gain'],y,abs_tol=1e-11)
        key=t['race_screen'],tuple(t['root_moves'][0]),tuple(t['root_moves'][j])
        all_pairs.setdefault(key,(line['family'],inputs(t,line['code']),y))
F,X,Y=zip(*all_pairs.values())
assert len(archive)==960 and len(set(F))==89 and len(F)==1637
X=np.array([[x[k] for k in sorted(m['coef'])] for x in X]);Y=np.array(Y);F=np.array(F)
def fit(x,y):
    mu=x.mean(0);sd=x.std(0).clip(.05)
    z=np.clip((x-mu)/sd,-4,4);z0=z.mean(0);z-=z0
    v=y.clip(-.25,.25)
    w=np.linalg.solve(z.T@z+.15*len(x)*np.eye(47),z.T@(v-v.mean()))
    return mu,sd,w,v.mean()-w@z0
mu,sd,ww,intercept=fit(X,Y)
err=np.max(abs(np.array([m['coef'][k] for k in sorted(m['coef'])])-ww))
assert err<1e-10 and abs(m['intercept']-intercept)<1e-10
hat=np.zeros(len(Y))
for family in set(F):
    b=F!=family
    mu,sd,w,bias=fit(X[b],Y[b])
    hat[~b]=bias+np.clip((X[~b]-mu)/sd,-4,4)@w
corr=np.corrcoef(Y,hat)[0,1]
assert abs(corr-load(gate/'training.json')['family_cv']['all']['corr'])<1e-9
print('refit, max abs err',err,'cv',corr,'N',len(F))
assert [t['i'] for t in trace['events']]==list(range(28))
picks=[]
for t in trace['events']:
    if not t.get('proposal'):continue
    j=t['proposal']
    d=[log(b)-log(a) for a,b in zip(t['scores8'][:8],t['scores8'][8*j:8*j+8])]
    gain=predict(m,inputs(t,2))
    assert abs(gain-t['prediction'])<1e-11
    assert t['pick']==(j if gain>0 else 0)
    assert trace['actions'][t['i']]==t['root_moves'][t['pick']]
    picks.append(dict(i=t['i'],t=t['tl'],j=j,gain=gain,d=statistics.fmean(d),pick=t['pick'],action=trace['actions'][t['i']]))
r.update(picks=picks,actions=trace['actions'],times=trace['step_ms'],loaded=len(receipt),cv=corr)
census=root/'gkbench-paradigm-20261214/lin-a2/census/core.jsonl'
check=[]
for l in census.read_text().splitlines():
    v=json.loads(l)
    if (v['index'],v['i']) in [(2,0),(2,1),(52,1),(52,2)]:
        logrow=load(gate/f"out/{v['index']:04d}-gate.json")
        assert logrow['actions'][v['i']]==v['action']
        check.append([v[k] for k in ('index','i','tl','mac_p0','mac_p1','evals','action','held','cut')])
assert len(check)==4
r.update(cross=check)
# A deliberately small constructed example for late posterior updating.
race=module_at('racepost',root/'gkbench-asp-race-fast-20261212/vendor/runtime/s2/race.py')
u=[950,1050,970,990];v=[1050,950,1030,1010];scale=statistics.fmean(u+v)
D=[(j-i)/scale for i,j in zip(u,v)]
dm=statistics.fmean(D);se2=statistics.variance(D)/4
mu0=.024*math.log(.2/.8);m1,v1=race.mix_post(dm,se2,mu0,.79,.044,.226)
loss=math.sqrt(v1)*math.exp(-m1**2/2/v1)/math.sqrt(2*math.pi)+m1*.5*math.erfc(-m1/math.sqrt(2*v1))
r.update(teach=dict(u=u,v=v,d=D,avg=dm,se=math.sqrt(se2),mu0=mu0,m=m1,sd=math.sqrt(v1),loss=loss))
assert m1<0 and loss>.002 and abs(m1)<1.5*math.sqrt(v1)
assert abs(picks[0]["d"]-rows[3]["mean"])<1.e-12
print(r["picks"],r['cross'],r['teach'])
(Path(sys.argv[1]) if len(sys.argv) == 2 else Path(__file__).with_name('example.json')).write_text(json.dumps(r,indent=2))
