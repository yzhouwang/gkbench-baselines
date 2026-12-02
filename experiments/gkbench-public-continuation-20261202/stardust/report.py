from pathlib import Path
import csv,json,math,sys
from statistics import fmean
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'learn'))
from public_policy import PublicPolicy
from gkbench import engine
def main():
    engine.setup()
    policies={k:PublicPolicy(k,threads=1) for k in ('old','new')}
    panel=json.loads((HERE/'panel.json').read_bytes())
    outputs=[];details=[];summary={}
    sums={}
    for q in panel['questions']:
        doc=json.loads((HERE/'rows'/(q['id']+'.json')).read_bytes())
        sums[q['id']]=dict(opportunities=doc['total_opportunities'],cases=len(doc['cases']))
        for c in doc['cases']:
            target=c['target']; n=len(c['ranked']); pilot=[r for r in c['rows'] if r['domain']=='fit']; valid=[r for r in c['rows'] if r['domain']=='test']
            def val(i):return fmean(math.log1p(r['scores'][i]) for r in pilot)
            play=max(target,key=val);delay=max([j for j in range(n) if j not in target],key=val)
            pairs=[(r['scores'][play],r['scores'][delay]) for r in valid]; assert all(min(v)>0 for v in pairs)
            logs=[math.log(a/b) for a,b in pairs]
            for j,(a,b) in enumerate(pairs):details.append(dict(id=q['id'],stage=c['stage'],turn=c['turn'],remaining=c['remaining'],j=j,play=a,defer=b))
            helped=sum(a>b for a,b in pairs); equal=sum(a==b for a,b in pairs)
            entry=dict(id=q['id'],family=q['family'],stage=c['stage'],turn=c['turn'],remaining=c['remaining'],defer_id=c['action_names'][delay],
                       ratio=100*math.expm1(fmean(logs)),wtl=[helped,equal,len(pairs)-helped-equal])
            for mode,pi in policies.items():
                act=list(pi.act(c['obs']));entry[mode+'_plays']=c['ranked'].index(act) in target
            outputs.append(entry)
    for q in sums:
        o=[x for x in outputs if x['id']==q]
        if len(o)==2:sums[q]['sign_switch']=(o[0]['ratio']*o[1]['ratio']<0)
    for phase in ['first','last']:
        rows=[x for x in outputs if x['stage']==phase]; d=[x for x in details if x['stage']==phase]
        if d:summary[phase]=dict(families=len(rows),pairs=len(d),ratio=100*math.expm1(fmean(math.log(x['play']/x['defer']) for x in d)),wtl=[sum(x['wtl'][i] for x in rows) for i in range(3)])
    with (HERE/'decks.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(details[0]));w.writeheader();w.writerows(details)
    (HERE/'summary.json').write_text(json.dumps(dict(cases=outputs,coverage=sums,by_phase=summary),indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(dict(cases=outputs,by_phase=summary),ensure_ascii=False))
if __name__=='__main__':main()
