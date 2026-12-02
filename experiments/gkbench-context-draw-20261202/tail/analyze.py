from collections import Counter,defaultdict
import csv
from itertools import product
import json
import numpy as np
from common import *

def pctlog(v):return 100*float(np.expm1(v))
def interval(v):return list(map(float,np.quantile(v,[.025,.975])))
def symmetric_test(v):
    signs=np.array(list(product((-1,1), repeat=len(v))))
    return float(np.mean(np.abs(np.mean(signs*v[None,:],axis=1))>=abs(np.mean(v))-1e-9))
def ci(x,indices):
    return {'mean':float(np.mean(x)),'ci':interval(x[indices].mean(axis=1)),'positive':int(np.sum(x>0)),'negative':int(np.sum(x<0)),'zero':int(np.sum(x==0))}

def main():
    source.init()
    from gkbench import engine
    import os
    stock=Path(os.environ['GKMS_ROOT'])/'GakumasCLI/native/build/libgkmscore.dylib'
    assert Path(engine.native()[0].lib._name).resolve()==stock.resolve()
    manifest=read(HERE/'manifest.json'); stats=defaultdict(Counter);allrows=[];wp=defaultdict(list);replays=[]
    for job in manifest['jobs']:
        state=read(HERE/'states'/job['path'])
        c=state['case']
        r={'id':c['id'],'plan':c['plan'],'slot':job['slot'],'rng':state['rng']}
        for method in ('uinet','fan'):
            s=stats[method]
            for side in ('a','b'):
                p=HERE/'receipts'/method/side/job['path'];g=read(p)
                assert g['state_sha']==job['sha']
                ref=restore(c,state[side]); moves=g['moves']; cpu=0.
                for m in moves:
                    assert m['public']==source.digest(source.enc(ref.obs()))
                    a=tuple(m['move'])
                    assert a in ref.legal()
                    ref.step(a)
                    s['moves']+=1;s['cpu']+=m['cpu'];s['wall']+=m['wall'];s['hard']+=int(m['hard']);s['cutoff']+=int(m['cutoff']);cpu+=m['cpu']
                    if not m['forced']:wp[method].append(m['wall'])
                assert ref.finished and ref.score==g['score']
                replays.append(dict(id=c['id'],side=side,method=method,slot=job['slot'],state_sha=job['sha'],receipt_sha=sha(p),moves=len(moves),score=ref.score))
                r[f'{method}_{side}']=ref.score;r[f'{method}_{side}_cpu']=cpu
                r[f'{method}_{side}_first']=json.dumps(moves[0]['move'])
        r['uinet_difference']=r['uinet_a']-r['uinet_b'];r['fan_difference']=r['fan_a']-r['fan_b']
        r['difference_of_differences']=r['fan_difference']-r['uinet_difference']
        r['controller_log_ratio']=np.mean([np.log(r[f'fan_{s}']/r[f'uinet_{s}']) for s in ('a','b')])
        allrows.append(r)
    report={}
    for q in sorted(set(x['id'] for x in allrows)):
        rows=[x for x in allrows if x['id']==q]
        n=len(rows);inds=np.random.default_rng(618240).integers(n,size=(20000,n))
        est={}
        for label in ('uinet_difference','fan_difference','difference_of_differences','controller_log_ratio','uinet_a','uinet_b','fan_a','fan_b'):
            arr=np.array([x[label] for x in rows]);est[label]=ci(arr,inds)
            if label=='difference_of_differences':est[label]['sign_flip_p_if_symmetric']=symmetric_test(arr)
        gain=est['controller_log_ratio']
        est['controller_geomean_gain_pct']={'point':pctlog(gain['mean']),'ci':[pctlog(v) for v in gain['ci']]}
        est['first_public_action_disagreements']=sum(x['fan_'+side+'_first']!=x['uinet_'+side+'_first'] for x in rows for side in ('a','b'))
        report[q]=est
    n=len(allrows)
    with (HERE/'scores.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=allrows[0].keys());w.writeheader();w.writerows(allrows)
    for method,times in wp.items():
        stats[method]['free_moves']=len(times)
        stats[method]['free_wall_quantile_50_95_max_s']=list(map(float,np.quantile(times,[.5,.95,1.])))
    write(HERE/'stock-replay.json',replays)
    write(HERE/'summary.json',dict(screens=report,paired_suffixes=n,trajectories=len(replays),statistics=stats,
            stock_sha=sha(stock),independently_reproduced_poststates=read(HERE/'inverse.json')['bit_identical']))
    for q,e in report.items():
        print(q,[(k,v['mean'],v['ci']) for k,v in e.items() if 'difference' in k],e['controller_geomean_gain_pct'])
if __name__=='__main__': main()
