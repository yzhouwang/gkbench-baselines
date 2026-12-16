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
