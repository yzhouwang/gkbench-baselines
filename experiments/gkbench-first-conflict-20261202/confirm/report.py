"""Stock-rules replay and two predeclared paired comparisons on completely fresh deals."""
import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import statistics
import sys

import numpy as np
import run_confirm as run

HERE = run.HERE
read = lambda path: json.loads(path.read_bytes())
PLAN = read(run.PANEL)
ARMS = run.ARMS
METRICS = ('verified_requests','requested_transitions','zero_expansion_calls','below_10000_calls','above_10000_calls',
           'native_expansions','native_searches','native_rollouts','world_actions','policy_cpu_seconds','cutoff','hard_timeout',
           'first_flips','first_strict_flips','completed_first_comparisons','early_stop')


def file(arm,qid,slot):
    return run.out/'wall'/arm/qid/f'{slot}.json'


def truth(row,q,slot,arm,scope,model,cache):
    path = file(arm,q['id'],slot)
    fingerprint = run.runner.sha(path)
    assert row['seed']==q['seeds'][slot] and row['deal']==slot and row['id']==q['id'] and row['arm']==arm
    assert row['model_sha256']==model and row['scope_sha256']==run.PANEL_HASH and row['policy_manifest_sha256']==scope
    assert row['mode']=='wall' and row['finished'] and row['replay_verified'] and row['threads']==2
    cap = 12000 if arm=='base12' else 10000
    for move in row['moves']:
        meta=move['metrics']
        if meta.get('hard_timeout'):
            continue
        assert meta['native_transition_cap']==cap
        assert meta.get('requested_transitions',0)==cap*meta.get('verified_requests',0)
        if not meta.get('cutoff'):
            assert meta.get('verified_requests',0)==meta.get('native_searches',0)
    key=str(path.relative_to(HERE))
    if cache.get(key,{}).get('sha256')!=fingerprint:
        from gkbench.referee import Referee
        qp=run.runner.P3/'questions'/(q['id']+'.json')
        assert run.runner.sha(qp)==q['sha256']
        ref=Referee(read(qp),row['seed'])
        for i,move in enumerate(row['moves']):
            assert not ref.finished and tuple(move['action']) in ref.legal(),(key,i,move)
            ref.step(move['action'])
        assert ref.finished and ref.score==row['score'],key
        cache[key]=dict(sha256=fingerprint,score=ref.score,steps=ref.decisions,verified=True)


def cost(records):
    costs=Counter({k:0 for k in METRICS})
    elapsed=[]
    for row in records:
        for m in row['moves']:
            costs.update({k:m['metrics'].get(k,0) for k in METRICS})
            elapsed.append(m['seconds'])
    costs.update(games=len(records),decisions=len(elapsed),decision_wall_seconds=sum(elapsed),
                 p95_decision_seconds=float(np.quantile(elapsed,.95)))
    return dict(costs)


def effect(rows, denominator):
    groups=defaultdict(lambda:defaultdict(list))
    pairs=[]
    for row in rows:
        a,b=row['first'],row[denominator]
        log=math.log(a/b) if min(a,b)>0 else float('nan')
        groups[row['specialty']][row['family']].append(log);pairs.append((a,b,log))
    bytype=np.array([list(families.values()) for families in groups.values()],dtype=float)
    assert bytype.shape[:2]==(6,2)
    n=bytype.shape[2]
    rng=np.random.default_rng(20261202)
    nboot=20000
    # All deals from each resampled family stay paired, with independent draws within each specialty.
    indices=rng.integers(2,size=(nboot,6,2,1))
    samples=np.take_along_axis(bytype[None],indices,axis=2)
    family=np.nanmean(samples,axis=(1,2,3))
    nestedidx=rng.integers(n,size=(nboot,6,2,n))
    nested=np.nanmean(np.take_along_axis(samples,nestedidx,axis=3),axis=(1,2,3))
    pct=lambda d:100*np.expm1(d)
    ci=lambda d:pct(np.quantile(d,[.025,.975])).tolist()
    scores1=[a for a,b,_ in pairs];scores0=[b for a,b,_ in pairs]
    geom=lambda g:float(pct(np.nanmean(g))) if np.isfinite(g).any() else None
    group_ci=[(g,geom(v)) for g,v in zip(groups,bytype)]
    return dict(denominator=denominator, pairs=len(pairs),positive=sum(math.isfinite(l) for a,b,l in pairs),
                ratio=geom(bytype),cluster95=ci(family),nested95=ci(nested),
                first_mean=statistics.mean(scores1),other_mean=statistics.mean(scores0),
                arithmetic_change=100*(statistics.mean(scores1)/statistics.mean(scores0)-1),
                wtl=[sum(a>b for a,b,_ in pairs),sum(a==b for a,b,_ in pairs),sum(a<b for a,b,_ in pairs)],
                by_specialty=dict(group_ci))


def describe(summary):
    fmt=lambda v:f'{v:+.2f}%'
    ci=lambda a:f'{fmt(a[0])} 至 {fmt(a[1])}'
    lines=['# 相近搜索预算下的 HIF 新牌序复验','',
           f"同一批 12 个 HIF 题族，每个用 {summary['slots']} 个新练习牌序，共 {summary['triples']} 组完整的三臂对照。六种专精各有两个题族。每组的三个算法都在同一台机器上运行，每步两个原生线程，限时 10 秒。",'',
           '| 同牌序比较 | 几何分数变化 | 分专精重抽题族的 95% 区间 | 同时重抽题族与牌序的 95% 区间 | 胜／平／负 | 算术均分变化 |',
           '|---|---:|---:|---:|---:|---:|']
    for key,desc in [('primary','主比较：先协调 10k / 原顺序 12k'),('secondary','次比较：先协调 10k / 原顺序 10k')]:
        s=summary[key]
        lines.append(f"| {desc} | {fmt(s['ratio'])} | {ci(s['cluster95'])} | {ci(s['nested95'])} | {'/'.join(map(str,s['wtl']))} | {fmt(s['arithmetic_change'])} |")
    lines.extend(['','几何分数变化只计同局双方均得正分的配对。主、次比较分别有 '+str(summary['primary']['positive'])+'、'+str(summary['secondary']['positive'])+' 对进入统计。每个区间使用 20,000 次重抽。','',
                  '| 机器／策略 | 局数 | 决策 CPU 秒 | 决策耗时之和（秒） | 原生扩展 | 软／硬截止次数 | 终局均分 |',
                  '|---|---:|---:|---:|---:|---:|---:|'])
    for host,arms in summary['cost_by_host'].items():
        for arm in ARMS:
            c=arms[arm]
            lines.append(f"| {host} / {arm} | {c['games']} | {c['policy_cpu_seconds']:.1f} | {c['decision_wall_seconds']:.1f} | {c['native_expansions']:,} | {c['cutoff']}/{c['hard_timeout']} | {c['mean_score']:,.0f} |")
    lines.extend(['','12k 对照将单次原生提案上限增加 20%，由第一轮测得的算法额外开销决定。原生搜索可能提前停下，具体消耗也取决于策略选了哪些动作。以下为实际用量。','',
                  '| 主机 | 先协调 10k / 原顺序 12k CPU | 先协调 10k / 原顺序 12k 扩展 | 先协调 10k / 原顺序 10k CPU |',
                  '|---|---:|---:|---:|'])
    for h,arms in summary['cost_by_host'].items():
        b=arms['first']
        x=arms['base12']
        a=arms['base']
        lines.append(f"| {h} | {b['policy_cpu_seconds']/x['policy_cpu_seconds']:.3f}× | {b['native_expansions']/x['native_expansions']:.3f}× | {b['policy_cpu_seconds']/a['policy_cpu_seconds']:.3f}× |")
    lines.extend(['','决策 CPU 时间由策略子进程逐步汇总，含原生线程执行时间；决策墙钟时间包含各次决策请求与应答，同组三臂均在同一台机器，未计模型加载与跨机传输。两台机器分配到不同题族，机器间原始秒数不可用于推算硬件加速比。硬截止会中止进程，缺失的当步 CPU 用量无法恢复。'])
    c=summary['costs']['base12']
    lines.extend(['',f"12k 策略的 {c['verified_requests']:,} 次原生提案调用均记录所请求的 12,000 扩展上限。其中 {c['above_10000_calls']:,} 次实际扩展超过 10,000，{c['below_10000_calls']:,} 次在 10,000 以下结束。单凭提前结束计数无法区分精确残局和其他停止规则。",'',
                  f"独立使用官方 rules 67 原始内核，核对 {summary['games']} 局的 {summary['stock_steps']:,} 个合法动作并逐局复现终分。每条回执含模型、公共策略源码清单及运行时 SHA。所用题族与第一轮相同，本轮检验新牌序上的表现。",'',
                  '## English summary','',
                  f"On {summary['triples']} held-out deals across 12 repeated HIF families, first-conflict reconciliation at a 10k native transition cap scored {fmt(summary['primary']['ratio'])} against the original backup order at 12k and {fmt(summary['secondary']['ratio'])} against the original at 10k. The 12k cap approximates the prior measured compute difference. Each complete triple used one machine, and all final scores were independently replayed with the stock rules-67 engine.",'',
                  '[冻结面板与假设](panel.json) · [逐局三臂分数](scores.csv) · [统计与计量](summary.json) · [原始内核逐局复核](stock-replay.json)',''])
    (HERE/'RESULTS.md').write_text('\n'.join(lines))


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--two',action='store_true');ap.add_argument('--progress',action='store_true')
    args=ap.parse_args()
    from gkbench import engine
    native=Path(engine.native()[0].lib._name).resolve()
    assert native.name=='libgkmscore.dylib' and engine.provenance()['rules_version']==67
    stock_sha=run.runner.sha(native)
    cache_path=HERE/'stock-replay.json'
    prior=read(cache_path) if cache_path.exists() else {}
    assert not prior or prior['kernel']==stock_sha
    cache=prior.get('checks',{})
    slots=2 if args.two else 4
    rows=[];docs=defaultdict(list);host_docs=defaultdict(lambda:defaultdict(list))
    manifest=run.runner.sha(run.SOURCE)
    model=run.runner.sha(run.WS/'third_party/gkmsuinet/repo/model/gkms_uinet.onnx')
    for i,q in enumerate(PLAN['questions']):
        for slot in range(slots):
            triple={}
            for arm in ARMS:
                path=file(arm,q['id'],slot)
                if not path.exists():continue
                row=read(path);truth(row,q,slot,arm,manifest,model,cache);triple[arm]=row
            if set(triple)!=set(ARMS):continue
            assert len({r['host'] for r in triple.values()})==1
            assert len({r['kernel_sha256'] for r in triple.values()})==1
            host=triple['base']['host']
            for arm,r in triple.items():
                docs[arm].append(r);host_docs[host][arm].append(r)
            rows.append(dict(question=q['id'],family=q['family'],specialty=q['specialty'],slot=slot,seed=q['seeds'][slot],
                             host=host,**{arm:r['score'] for arm,r in triple.items()}))
    run.original_write(cache_path,dict(kernel=stock_sha,checks=cache))
    print('stock replay receipts',len(cache),'complete triples',len(rows),flush=True)
    if args.progress:return
    assert len(rows)==len(PLAN['questions'])*slots
    costs={arm:cost(records) for arm,records in docs.items()}
    by_host={h:{arm:dict(cost(rec),mean_score=statistics.mean(x['score'] for x in rec))
                for arm,rec in arms.items()} for h,arms in host_docs.items()}
    steps=sum(len(doc['moves']) for rec in docs.values() for doc in rec)
    scorefile=HERE/'scores.csv'
    with scorefile.open('w',newline='') as fp:
        writer=csv.DictWriter(fp,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    result=dict(slots=slots,triples=len(rows),games=len(rows)*3,primary=effect(rows,'base12'),
                secondary=effect(rows,'base'),costs=costs,cost_by_host=by_host,stock_steps=steps,
                native_kernel_by_host={h:sorted({r['kernel_sha256'] for rec in a.values() for r in rec}) for h,a in host_docs.items()},
                model_sha256=model,panel_sha256=run.PANEL_HASH,source_manifest_sha256=manifest,stock_sha256=stock_sha)
    run.original_write(HERE/'summary.json',result)
    describe(result)
    print(json.dumps({k:result[k] for k in ('primary','secondary')},ensure_ascii=False))


if __name__=='__main__':
    main()
