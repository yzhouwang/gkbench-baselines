"""Audit trajectories with the stock native referee, then compute all five prospective contrasts."""
import argparse
import csv
from collections import Counter, defaultdict
import math
from pathlib import Path
import statistics

import numpy as np
from gkbench import engine
from gkbench.referee import Referee
import run

HERE = run.HERE
PLAN = run.read(run.PANEL)
ARMS = PLAN['arms']
CONTRASTS = [('new_plan','fan'),('new_plan','old_plan'),('new','old'),('old_plan','old'),('new_plan','new')]
NAMES = dict(old='原公开策略',new='学习公开策略',old_plan='原策略＋条件规划',new_plan='学习策略＋条件规划',fan='公开版 FanBudget')
read = run.read

def verify(path, row, q, slot, arm, checks):
    assert (row['id'],row['seed'],row['arm'],row['scope_sha256']) == (q['id'],q['seeds'][slot],arm,run.PANEL_SHA)
    assert row['replay_verified'] and row['finished'] and row['threads']==2
    assert row['model_sha256']=='5895807a112ca6eec82bbe2dd252a27b140add528e1f33db841eef7c92057824'
    assert row['policy_manifest_sha256']==run.runner.sha(run.freeze(arm))
    rel=str(path.relative_to(HERE))
    fingerprint=run.runner.sha(path)
    if checks.get(rel,{}).get('sha256')==fingerprint:
        return
    cfg=run.runner.P3/'questions'/f"{q['id']}.json"
    assert run.runner.sha(cfg)==q['sha256']
    ref=Referee(read(cfg),row['seed'])
    for i,m in enumerate(row['moves']):
        action=tuple(m['action'])
        assert not ref.finished and action in ref.legal(),(rel,i,action)
        ref.step(action)
    assert ref.finished and ref.score==row['score'],rel
    checks[rel]=dict(sha256=fingerprint,score=ref.score,steps=ref.decisions)

def stats(rows, arm, base):
    z=defaultdict(lambda:defaultdict(list))
    wins=ties=losses=positive=0
    for row in rows:
        a,b=row[arm],row[base]
        wins+=a>b
        ties+=a==b
        losses+=a<b
        delta=math.log(a/b) if min(a,b)>0 else float('nan')
        positive+=math.isfinite(delta)
        z[row['specialty']][row['family']].append(delta)
    cube=np.asarray([list(d.values()) for d in z.values()],dtype=float)
    assert cube.shape[:2]==(6,2)
    resample=np.random.default_rng(20261202)
    family_idx=resample.integers(2,size=(20000,6,2,1))
    blocks=np.take_along_axis(cube[None],family_idx,axis=2)
    seed_idx=resample.integers(cube.shape[2],size=(20000,6,2,cube.shape[2]))
    nest=np.take_along_axis(blocks,seed_idx,axis=3)
    def ci(samples):
        return (100*np.expm1(np.quantile(np.nanmean(samples,axis=(1,2,3)),[.025,.975]))).tolist()
    percent=lambda x:100*math.expm1(float(np.nanmean(x)))
    return dict(arm=arm,base=base,geometric=percent(cube),cluster_ci=ci(blocks),nested_ci=ci(nest),
                positive=positive,wtl=[wins,ties,losses],arithmetic=100*(statistics.mean(r[arm] for r in rows)/statistics.mean(r[base] for r in rows)-1),
                specialty={s:percent(a) for s,a in zip(z,cube)})

def costs(docs):
    totals=Counter()
    elapsed=[]
    for doc in docs:
        for move in doc['moves']:
            metrics=move['metrics']
            elapsed.append(move['seconds'])
            for k,v in metrics.items():
                if isinstance(v,(bool,int,float)):
                    totals[k]+=v
    return dict(games=len(docs),decisions=len(elapsed),sum_wall=sum(elapsed),p95_wall=float(np.quantile(elapsed,.95)),
                max_wall=max(elapsed),counters=dict(totals),mean_score=statistics.mean(r['score'] for r in docs))

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--progress',action='store_true')
    ap.add_argument('--slots',type=int,choices=(2,4),default=4)
    opts=ap.parse_args()
    train=read(HERE.parent/'learn/plan.json')
    evalfamilies={q['family'] for q in PLAN['questions']}
    trainfamilies={r[1] for r in train['train']}
    assert evalfamilies==set(train['heldout'])
    assert len(trainfamilies)==24 and trainfamilies.isdisjoint(evalfamilies)
    engine.setup()
    kernel=Path(engine.native()[0].lib._name).resolve()
    assert kernel.name=='libgkmscore.dylib' and engine.provenance()['rules_version']==67
    fp=run.runner.sha(kernel)
    store=HERE/'stock-audit.json'
    saved=read(store) if store.exists() else {'kernel':fp,'checks':{}}
    assert saved['kernel']==fp
    checked=saved['checks']
    rows=[]
    documents=defaultdict(list)
    byhost=defaultdict(lambda:defaultdict(list))
    for q in PLAN['questions']:
        for slot in range(opts.slots):
            match={}
            for a in ARMS:
                path=HERE/'receipts/wall'/a/q['id']/f'{slot}.json'
                if path.exists():
                    row=read(path)
                    verify(path,row,q,slot,a,checked)
                    match[a]=row
            if set(match)!=set(ARMS):
                continue
            assert len({r['host'] for r in match.values()})==len({r['kernel_sha256'] for r in match.values()})==1
            host=match['fan']['host']
            rows.append(dict(question=q['id'],family=q['family'],specialty=q['specialty'],host=host,slot=slot,seed=q['seeds'][slot],
                             **{a:r['score'] for a,r in match.items()}))
            for a,doc in match.items():
                documents[a].append(doc)
                byhost[host][a].append(doc)
    run.ORIGINAL_WRITE(store,saved)
    print('completed stock replays',len(checked),'complete quintuples',len(rows),flush=True)
    if opts.progress:
        return
    assert len(rows)==len(PLAN['questions'])*opts.slots
    with (HERE/'scores.csv').open('w',newline='') as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)
    effects=[stats(rows,a,b) for a,b in CONTRASTS]
    interaction_rows=[dict(row, planned_gain=row['new_plan']*row['old'],
                           unplanned_gain=row['old_plan']*row['new']) for row in rows]
    interaction=stats(interaction_rows,'planned_gain','unplanned_gain')
    bare=stats(rows,'old','fan')
    allcosts={a:costs(rs) for a,rs in documents.items()}
    hosts={h:{a:costs(rs) for a,rs in arms.items()} for h,arms in byhost.items()}
    summary=dict(deals=len(rows),slots=opts.slots,effects=effects,interaction=interaction,bare_vs_fan=bare,costs=allcosts,hosts=hosts,
                 total_verified_moves=sum(x['decisions'] for x in allcosts.values()),rules=67,plan_sha=run.PANEL_SHA)
    run.ORIGINAL_WRITE(HERE/'summary.json',summary)
    write_report(summary)

def write_report(s):
    fmt=lambda v:f'{v:+.2f}%'
    interval=lambda v:' 至 '.join(map(fmt,v))
    text=['# HIF 公共续行策略配对实战 / Paired public-policy evaluation','',
      f"12 个 HIF 卡组家族，六种专精各两个，均排除于本轮训练。每家族 {s['slots']} 个新牌序，{s['deals']} 组完整五臂。每步均限 10 秒，独立工作进程只读取公共观测以及裁判提供的一份打乱世界。同一题同一牌序的五种打法在同一台机器上各自从头打到终局。",'',
      '| 比较 | 配对几何差 | 95% 家族区间 | 95% 家族及牌序区间 | 胜／平／负 | 算术均分差 |','|---|---:|---:|---:|---:|---:|']
    for e in s['effects']:
        text.append(f"| {NAMES[e['arm']]} / {NAMES[e['base']]} | {fmt(e['geometric'])} | {interval(e['cluster_ci'])} | {interval(e['nested_ci'])} | {'／'.join(map(str,e['wtl']))} | {fmt(e['arithmetic'])} |")
    interaction=s['interaction']
    text+=['',f"探索性交互分析将规划下的学习增益除以无规划下的学习增益，比分变化为 {fmt(interaction['geometric'])}，家族与牌序重抽区间 {interval(interaction['nested_ci'])}。"]
    bare=s['bare_vs_fan']
    text+=['',f"资源受限时的补充比较中，原公开策略相对公开版 FanBudget 的几何比分为 {fmt(bare['geometric'])}，双层区间 {interval(bare['nested_ci'])}，胜／平／负 {'／'.join(map(str,bare['wtl']))}。实际在线 CPU 秒及耗时列在下表。"]
    text+=['','第一行为预设主比较，余下四行为策略与规划消融。区间用 20,000 次按专精分层的配对重抽，牌序与算法一同抽样。算术均分反映题目计分尺度不同的影响。','',
           '| 主机与策略 | 局数 | 终局均分 | 决策累计 CPU 秒 | 累计墙钟秒 | P95 单步秒 | 软／硬截止 |','|---|---:|---:|---:|---:|---:|---:|']
    for h,arms in s['hosts'].items():
        for a in ARMS:
            c=arms[a]; n=c['counters']
            text.append(f"| {h} · {NAMES[a]} | {c['games']} | {c['mean_score']:,.1f} | {n.get('policy_cpu_seconds',0):.2f} | {c['sum_wall']:.2f} | {c['p95_wall']:.3f} | {n.get('cutoff',0)}/{n.get('hard_timeout',0)} |")
    text+=['','| 规划策略 | 实战完成计划比较 | 选用条件方案 | 改根动作 | 后续规则命中／机会 | 新牌出现后命中／机会 | 遇到未匹配手牌仍有合法规则 |','|---|---:|---:|---:|---:|---:|---:|']
    for a in ('old_plan','new_plan'):
        n=s['costs'][a]['counters']
        text.append(f"| {NAMES[a]} | {n.get('complete_comparisons',0)} | {n.get('selected_plan',0)} | {n.get('root_changed',0)} | {n.get('option_hits',0)}／{n.get('option_opportunities',0)} | {n.get('post_draw_hits',0)}／{n.get('post_draw_opportunities',0)} | {n.get('unseen_hand_hits',0)} |")
    text+=['','上表仅统计真实轨迹上的执行。新牌按手牌多重集中新出现的牌定义。回退由对应版本的公开策略接手。规划器在内部验证时的计数另存为 `validation_*`。']
    text+=['',f"原版规则 67 裁判独立核验 {s['deals']*5} 局、{s['total_verified_moves']:,} 个合法动作及所有终分。CPU 为选招进程计时，墙钟含单个公开世界的导出、请求传输和返回；不含单局启动及赛后回放。两台主机分别分配不同家族，跨主机的绝对速度不可直接比较。", '',
           '## English','',f"All five policies played the same {s['deals']} fresh deals in 12 HIF families. Scores were independently reproduced with the stock rules-67 referee. The first contrast is the predeclared primary endpoint. All other contrasts are exploratory.",'',
           '[得分与成本图](score-cost.png) · [冻结面板](panel.json) · [逐局分数](scores.csv) · [统计与搜索计量](summary.json) · [原版裁判核验](stock-audit.json)','']
    (HERE/'RESULTS.md').write_text('\n'.join(text))

if __name__=='__main__':
    main()
