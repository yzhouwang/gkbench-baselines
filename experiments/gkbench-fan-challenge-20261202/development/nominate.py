"""Select one finished development arm before any new HIF terminal scores are opened."""
from pathlib import Path
import json
import hashlib
import math
import statistics

HERE=Path(__file__).resolve().parent
STUDY=HERE.parent
WORK=STUDY.parent
SIX=WORK/'gkbench-six-20261201'
DEPS={'endgame':['gkbench-fan-challenge-20261202/endgame/challenger.py'],
      'proposer':['gkbench-fan-challenge-20261202/proposer/challenger.py','gkbench-fan-challenge-20261202/proposer/weights.json','gkbench-p4-20261201/reveal/options.py']}
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    qs=read(SIX/'confirm/panel.json')['questions']
    assert read(HERE/'routing-specs.json')==[], 'Active router must also be evaluated'
    rows={}
    for name in DEPS:
        pairs=[]
        for q in qs:
            for slot in (0,1):
                fn=Path(q['id'])/f'{slot}.json'
                a=read(SIX/'headroom/receipts/confirm/wall/A-fan_budget'/fn)
                b=read(HERE/'receipts/wall'/name/fn)
                assert all(x['replay_verified'] and x['finished'] for x in [a,b]) and a['seed']==b['seed']==q['seeds'][slot]
                if min(a['score'],b['score'])<=0: raise ValueError('zero score on nomination panel')
                pairs.append(dict(id=q['id'],seed=b['seed'],fan=a['score'],challenger=b['score'],seconds=sum(m['seconds'] for m in b['moves'])))
        logs=[math.log(r['challenger']/r['fan']) for r in pairs]
        rows[name]=dict(mean_log=statistics.mean(logs),geometric_pct=100*math.expm1(statistics.mean(logs)),seconds=sum(r['seconds'] for r in pairs),win=sum(v>0 for v in logs),tie=logs.count(0),loss=sum(v<0 for v in logs),pairs=pairs)
    result=max(rows,key=lambda n:(rows[n]['mean_log'],-rows[n]['seconds']))
    (HERE/'scores.json').write_text(json.dumps(rows,indent=2)+'\n')
    print({n:{k:v for k,v in d.items() if k!='pairs'} for n,d in rows.items()})
    target=STUDY/'challenger.py'
    text=f'"""Frozen nomination. See match/nomination.json for source hashes."""\nfrom {result}.challenger import Challenger\n'
    plan=STUDY/'match/nomination.json'
    if target.exists() and target.read_text()!=text:raise ValueError('Nomination changed')
    target.write_text(text)
    files=[str(target.relative_to(WORK))]+DEPS[result]
    nomination=dict(name=result,files={k:sha(WORK/k) for k in files},selection_manifest_sha256=sha(HERE/'scores.json'))
    if plan.exists() and read(plan)!=nomination:raise ValueError('Nomination changed')
    plan.write_text(json.dumps(nomination,indent=2)+'\n')
    print(nomination)
if __name__=='__main__':main()
