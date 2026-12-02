"""Recheck all three algorithms on exactly matched persisted rules-67 checkpoints."""
from collections import Counter
import csv
import numpy as np
from run import *
from gkbench import engine
from public_2b import VERSION, MODEL, card

def quantiles(a):
    return dict(zip(('p50','p95','max'), map(float,np.quantile(a,[.5,.95,1]))))

def pct(logs):
    return 100*np.expm1(logs)

def main():
    source.init()
    stock = Path(os.environ['GKMS_ROOT'])/'GakumasCLI/native/build/libgkmscore.dylib'
    assert Path(engine.native()[0].lib._name).resolve()==stock.resolve()
    scores, client_times, gpu_times = [], [], []
    totals = Counter()
    wave_ids={'AS-2JMM58RD','AS-43ZNEAEE','AS-BZW6C5KQ'}
    completed=[j for j in panel() if all(stored(j,s) for s in ('a','b'))]
    if len(completed)==16: jobs=panel()
    elif all(any(j['id']==k and j['slot']==0 for j in completed) for k in {j['id'] for j in panel()}):
        jobs=[j for j in panel() if j['slot']==0]
    else:
        jobs=[j for j in panel() if j['slot']==0 and j['id'] in wave_ids]
        assert all(all(stored(j,s) for s in ('a','b')) for j in jobs),'wait for complete first wave'
    for j in jobs:
        snap=state(j)
        row=dict(id=j['id'],family=snap['case']['family'],slot=j['slot'],plan=snap['case']['plan'],
                 collection=snap['case']['collection'])
        for side in ('a','b'):
            for method in ('2b','uinet','fan'):
                p=OUT/'runs'/side/j['path'] if method=='2b' else HERE/'receipts'/method/side/j['path']
                d=read(p)
                assert d['state_sha']==j['sha'] and d['id']==j['id'] and d['slot']==j['slot']
                ref=restore(snap['case'],snap[side])
                for m in d['moves']:
                    assert m['public']==publichash(ref.obs())
                    move=tuple(m['move']); assert move in ref.legal()
                    ref.step(move)
                    totals[method+'_moves']+=1
                    if method=='2b':
                        totals['2b_client_cpu']+=m['client_cpu']
                        totals['2b_client_wall']+=m['wall']
                        if m['forced']: totals['forced']+=1
                        elif m['meta'].get('public_cache_hit'): totals['cache_hits']+=1
                        else:
                            assert m['meta'].get('model')==MODEL and m['meta'].get('prompt_version')==VERSION
                            totals['network_calls']+=1
                            client_times.append(m['wall'])
                            if m['meta']['server_latency_ms'] is not None:
                                gpu_times.append(m['meta']['server_latency_ms']/1000)
                assert ref.finished and ref.score==d['score']
                row[method+'_'+side]=ref.score
        for m in ('2b','uinet','fan'):
            row[m+'_AminusB']=row[m+'_a']-row[m+'_b']
        scores.append(row)
    with (OUT/'scores.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(scores[0]));w.writeheader();w.writerows(scores)
    summary={'family_count':len(set(r['id'] for r in scores)), 'pairs':len(scores),
             'stats':dict(totals),'client_wall_seconds':quantiles(client_times),
             'service_wall_seconds':quantiles(gpu_times) if gpu_times else None,
             'rules':engine.provenance()['rules_version'],'stock_sha':sha(stock), 'prompt_sha':sha(OUT.parent/'public_2b.py')}
    rng=np.random.default_rng(202612022306)
    keys=sorted(set(r['id'] for r in scores))
    fi=rng.integers(0,len(keys),(30000,len(keys)))
    n_suffix=len(jobs)//len(keys)
    si=rng.integers(0,n_suffix,(30000,len(keys),n_suffix))
    for ref in ('uinet','fan'):
        byfamily=np.asarray([[np.mean([np.log((row[f'2b_{s}'])/row[f'{ref}_{s}']) for s in ('a','b')])
                         for row in scores if row['id']==key] for key in keys])
        assert np.isfinite(byfamily).all()
        means=byfamily[fi[:,:,None],si].mean(axis=(1,2))
        summary[ref]=dict(ratio_pct=float(pct(byfamily.mean())),family_percentages=dict(zip(keys,map(float,pct(byfamily.mean(axis=1))))),
                          hierarchical_ci_pct=pct(np.quantile(means,[.025,.975])).tolist())
    write(OUT/'summary.json',summary)
    cases={c['id']:c for c in read(HERE/'cases.json')}
    headings={'PLAN1':'Sense','PLAN2':'Logic','PLAN3':'Anomaly'}
    lines=['# 2B 作为抽牌后的公开续行','',
           f'固定 {len(keys)} 个题族的 {len(keys)} 个公开局面，每处沿用 {n_suffix} 个成对后缀，分别让 A 或 B 先入手。每种方法均在相同起点完成 {len(jobs)*2} 条续行，全部动作与终分均经原版 rules 67 裁判重放。以下按题族等权，分支与后缀在族内等权。单屏抽牌分差仅作描述，尤其一个后缀无法估计屏内随机方差。','',
           '| 2B 相对谁 | 几何终分 | 95% 区间（重抽题族和后缀） |','|---|---:|---:|']
    for ref in ('uinet','fan'):
        s=summary[ref];lo,hi=s['hierarchical_ci_pct']
        lines.append(f"| {ref} | {s['ratio_pct']:+.2f}% | {lo:+.2f}% 至 {hi:+.2f}% |")
    lines+=['','| 局面 | 类型 | A 先入手 | B 先入手 | 2B 的 A−B 平均终分 | UINet 的 A−B | FanBudget 的 A−B |','|---|---|---|---|---:|---:|---:|']
    for k in keys:
        rows=[r for r in scores if r['id']==k]
        lines.append(f"| {k} | {headings[rows[0]['plan']]} | {card(cases[k]['a_card'])} | {card(cases[k]['b_card'])} | "+' | '.join(f"{np.mean([r[m+'_AminusB'] for r in rows]):+,.0f}" for m in ('2b','uinet','fan'))+' |')
    same=lambda baseline:sum(np.sign(np.mean([r['2b_AminusB'] for r in scores if r['id']==k]))==np.sign(np.mean([r[baseline+'_AminusB'] for r in scores if r['id']==k])) for k in keys)
    lines+=['',f"同一局面的平均分差方向，2B 与 UINet 同号 {same('uinet')}/{len(keys)}，与 FanBudget 同号 {same('fan')}/{len(keys)}。价差精度受后缀数限制。", '',
            f"2B 有 {totals['2b_moves']} 次合法行动，其中 {totals['network_calls']} 次调用工作站模型、{totals['cache_hits']} 次复用完全相同公开输入、{totals['forced']} 次只有唯一合法动作。客户端总决策墙钟 {totals['2b_client_wall']:.2f} 秒，客户端进程 CPU {totals['2b_client_cpu']:.2f} 秒；客户端进程 CPU 未计入远端推理花费。进程同时有其他测评请求时，墙钟含服务队列。", '',
            '[冻结设计](design.md) · [原始分](scores.csv) · [重放统计与计时](summary.json) · [旧 Logic 提示适配器探针](original-bridge-logic.json)']
    (OUT/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    print(summary)

if __name__=='__main__':main()
