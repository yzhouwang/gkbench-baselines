"""Independent stock referee replay and paired comparisons. Family-weighted within collection."""
from common import *
from collections import Counter, defaultdict
from math import exp, log
from statistics import mean, median, quantiles
def ratio(rows, name):
    buckets=defaultdict(lambda:defaultdict(list))
    inc_zero=defaultdict(lambda:defaultdict(list))
    links=[(r['score'],r[name]) for r in rows]
    for r in rows:
        inc_zero[r['collection']][r['q']].append(log((r['score']+1)/(r[name]+1)))
        if r['score']>0 and r[name]>0:
            buckets[r['collection']][r['q']].append(log(r['score']/r[name]))
    agg=mean(mean(mean(deals) for deals in families.values()) for families in buckets.values())
    log1p_agg=mean(mean(mean(deals) for deals in families.values()) for families in inc_zero.values())
    return dict(geomean_pct=100*(exp(agg)-1),log1p_pct_all=100*(exp(log1p_agg)-1),positive=sum(a>0 and b>0 for a,b in links),wins=sum(a>b for a,b in links),ties=sum(a==b for a,b in links),losses=sum(a<b for a,b in links))
def main():
    setup(); selection=read(HERE/'selection.json')
    qmap={q['id']:q for q in read(PANEL)['questions']}
    reference={}
    for a,receipts,audit in [('fan',PREVIOUS/'bench/receipts/wall/fan',PREVIOUS/'bench/verified-fan.json'),('greedy',PREVIOUS/'greedy/receipts',PREVIOUS/'greedy/verified.json')]:
        reference[a]={(r['id'],r['slot']):(receipts/r['id']/f"{r['slot']}.json",r) for r in read(audit)['verified']}
    rows=[];summaries={};errors=[]
    for policy in ('alltypes-ckpt-v3-2b','alltypes-ckpt-cont3-v1-2b','alltypes-ckpt-v6a-2b','legacy-v3'):
        data=[];walls=[];server=[];devices=set();scored=0
        for p in sorted((HERE/policy).glob('*.json')):
            r=read(p)
            row={k:r[k] for k in ['q','slot','seed','collection','policy','plan','runtime']}
            q=qmap[row['q']];slot=row['slot']
            assert row['seed']==q['seeds'][slot] and r['selection_sha']==digest(HERE/'selection.json') and r['policy']==policy
            assert r['engine_sha']==digest(Path(engine.native()[0].lib._name))
            if policy.startswith('alltypes-'): assert r['build_sha']==digest(HERE.parent/'public_2b.py')
            devices.add((r['health']['model'],r['health'].get('device'),r['runtime']))
            if not r['finished']: errors.append(dict(**row,error=r['error']));continue
            assert r['health']['model']==('ckpt-v3-2b' if policy=='legacy-v3' else policy.removeprefix('alltypes-'))
            for a in ['fan','greedy','score']:
                ref=referee(q,slot)
                if a=='score': rr=r
                else:
                    refpath,verified=reference[a][(q['id'],slot)]
                    assert digest(refpath)==verified['receipt_sha']
                    rr=read(refpath)
                    assert rr['seed']==r['seed'] and rr['score']==verified['score']
                for m in rr['moves']:
                    action=tuple(m['action'])
                    assert action in ref.legal()
                    if a=='score':
                        assert m['legal']==len(ref.legal())
                        if m['legal']>1:
                            assert not m['fallback']
                            walls.append(m['wall']);server.append(m['server_latency_ms'])
                    ref.step(action)
                assert ref.finished and rr['score']==ref.score
                row[a]=ref.score
            row['moves']=len(r['moves']);data.append(row)
        if data:
            count=len(selection['legacy' if policy=='legacy-v3' else 'alltypes'])
            summaries[policy]=dict(expected=count,completed=len(data),games_vs_fan=ratio(data,'fan'),games_vs_greedy=ratio(data,'greedy'),free_steps=len(walls),p50_wall=median(walls),p95_wall=quantiles(walls,n=100,method="inclusive")[94],max_wall=max(walls),over_10s=sum(x>10 for x in walls),p50_server_ms=median(server),devices=sorted(devices))
            rows.extend(data)
    for newer,older in [('ckpt-cont3-v1-2b','ckpt-v3-2b'),('ckpt-v6a-2b','ckpt-v3-2b'),('ckpt-cont3-v1-2b','ckpt-v6a-2b')]:
        n='alltypes-'+newer; o='alltypes-'+older
        if n not in summaries or o not in summaries: continue
        prior={(r['q'],r['slot']):r['score'] for r in rows if r['policy']==o}
        joint=[dict(r,older=prior[(r['q'],r['slot'])]) for r in rows if r['policy']==n and (r['q'],r['slot']) in prior]
        if joint: summaries[n]['vs_'+older]=ratio(joint,'older')
    write(HERE/'results.json',dict(policies=summaries,rows=rows,errors=errors))
    print(json.dumps(summaries,indent=2,ensure_ascii=False))
if __name__=='__main__': main()
