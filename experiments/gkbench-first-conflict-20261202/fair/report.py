"""Analyse the predeclared paired fresh-deck intervention with equal weight per family."""
import csv
from collections import Counter
import json
import math
from pathlib import Path
import statistics

import numpy as np

import audit

HERE = audit.HERE
PANEL = audit.read(audit.MATCH / 'panel.json')
TYPES = PANEL['specialties']
BOOTSTRAP_SEED = 20261202
REPLICATES = 20000


def percent(logs):
    return 100 * math.expm1(statistics.mean(logs)) if logs else None


def fmt(number):
    return '—' if number is None else f'{number:+.2f}%'


def interval_text(values):
    return '—' if values is None else ' 至 '.join(map(fmt, values))


def get_data(case):
    expected = case['key']
    rows = []
    true_path = audit.out_path(case, -1)
    qa = audit.read(true_path) if true_path.exists() else None
    if qa is not None:
        assert qa['key'] == expected
    for j in range(audit.PLAN['worlds_expanded']):
        path = audit.out_path(case, j)
        if not path.exists():
            continue
        data = audit.read(path)
        assert data['key'] == expected and data['j'] == j and data['bank'] == case['bank']
        assert data['threads'] == 1
        base, first = data['base'], data['first']
        assert base['cutoffs'] == first['cutoffs'] == 0
        positive = base['score'] > 0 and first['score'] > 0
        rows.append(dict(key=expected, family=case['family'], specialty=case['specialty'],
                         question=case['id'], slot=case['slot'], turn=case['turn'], j=j,
                         deck_hash=data['deck_hash'], bank=case['bank'], base=base['score'],
                         first=first['score'], delta=first['score']-base['score'],
                         logratio=math.log(first['score']/base['score']) if positive else None,
                         base_cpu=base['cpu'], first_cpu=first['cpu']))
    return qa, rows


def bootstrap(log_groups):
    """Resample whole families, then as a sensitivity check paired decks within family draws."""
    if len(log_groups) < 2 or any(not len(g) for g in log_groups):
        return dict(cluster95=None, nested95=None)
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    count = len(log_groups)
    sampled = rng.integers(count, size=(REPLICATES, count))
    fixed = np.array([np.mean(g) for g in log_groups])[sampled].mean(axis=1)
    nested = np.zeros_like(sampled, dtype=float)
    for i, group in enumerate(log_groups):
        ix = sampled == i
        resample = rng.integers(len(group), size=(ix.sum(), len(group)))
        nested[ix] = np.asarray(group)[resample].mean(axis=1)
    def ci(values):
        return (100 * np.expm1(np.quantile(values, [0.025, 0.975]))).tolist()
    return dict(cluster95=ci(fixed), nested95=ci(nested.mean(axis=1)))


def aggregate(groups, count, closed):
    selected = [r for group in groups for r in group if r['j'] < count]
    complete = bool(groups) and closed and all(sum(r['j'] < count for r in gr) == count for gr in groups)
    positive = [r for r in selected if r['logratio'] is not None]
    summary = dict(complete=complete, pairs=len(selected), positive=len(positive),
                   wins=sum(r['delta'] > 0 for r in selected), ties=sum(r['delta'] == 0 for r in selected),
                   losses=sum(r['delta'] < 0 for r in selected))
    if not complete:
        return summary
    logs = [[r['logratio'] for r in group if r['j'] < count and r['logratio'] is not None] for group in groups]
    return dict(summary, ratio=percent([statistics.mean(g) for g in logs]) if all(logs) else None,
                mean_delta=statistics.mean(r['delta'] for r in selected),
                mean_base=statistics.mean(r['base'] for r in selected), mean_first=statistics.mean(r['first'] for r in selected),
                **bootstrap(logs))


def main():
    cases, screening, closed = audit.selection()
    groups = []
    cases_out = []
    true_checks = Counter()
    for c in cases:
        qa, rows = get_data(c)
        if qa is not None:
            true_checks['tested'] += 1
            true_checks['all'] += all(qa['checks'].values())
            for k, v in qa['checks'].items():
                true_checks[k] += bool(v)
            true_checks['later_cutoff'] += bool(qa['baseline_interrupted_later'])
            true_checks['pinned'] += bool(qa['order']['constrained'])
            true_checks['flagged'] += bool(qa['order']['flagged'])
        groups.append(rows)
        fulls = [r for r in rows if r['logratio'] is not None]
        cases_out.append(dict(key=c['key'], id=c['id'], turn=c['turn'], slot=c['slot'], base=c['base'], first=c['first'],
                              specialty=TYPES[c['specialty']], bank=c['bank'], pairs=len(rows),
                              primary=percent([r['logratio'] for r in fulls if r['j'] < audit.PLAN['worlds_primary']]),
                              overall=percent([r['logratio'] for r in fulls]),
                              wtl=[sum(r['delta']>0 for r in rows),sum(r['delta']==0 for r in rows),sum(r['delta']<0 for r in rows)],
                              constrained=None if qa is None else qa['order']['constrained']))
    primary = aggregate(groups, audit.PLAN['worlds_primary'], closed)
    expanded = aggregate(groups, audit.PLAN['worlds_expanded'], closed)
    statuses = Counter(s['status'] for s in screening)
    reasons = Counter(i for s in screening for i in s.get('issues', []))
    all_rows = [r for group in groups for r in group]
    columns = ['key','family','specialty','question','slot','turn','j','deck_hash','bank','base','first','delta','logratio','base_cpu','first_cpu']
    with (HERE/'paired.csv').open('w', newline='') as f:
        w=csv.DictWriter(f, columns); w.writeheader(); w.writerows(all_rows)
    summary = dict(screening=dict(statuses), exclusions_overlapping=dict(reasons), selected=len(cases),
                   specialty_coverage=dict(Counter(c['specialty'] for c in cases)),
                   selected_cases=cases_out, all_screening=screening, primary=primary, expanded=expanded,
                   replay=dict(true_checks), cpu_seconds=sum(r['base_cpu']+r['first_cpu'] for r in all_rows),
                   seed=BOOTSTRAP_SEED, bootstrap_replicates=REPLICATES, selected_final=closed)
    audit.write(HERE/'summary.json',summary)
    lines = ['# 首次动作分歧的独立牌序复核', '',
             '在两条实战轨迹第一次作出不同选择的同一局面，分别强制执行各自选择。之后双方都由发布版 FanBudget 续打，使用相同的搜索预算余额。每一对共享一个新抽的牌序与游戏 RNG，验证中新发牌序独立于原对局和候选搜索。','',
             '## 样本与结果', '',
             f"预先固定的 HIF 面板有 12 题、24 个配对对局。已读取 {24-statuses['pending']} 对，其中 {statuses['identical']} 对全程同动作，{statuses['eligible']} 对首次分歧通过匹配，{statuses['excluded']} 对首次分歧被排除。本复核按事先冻结的顺序选择 {len(cases)} 个不同题族，各保留至多一个分歧。",
             '', '排除原因可重叠。起始余额、结束余额、宽度、世界数、根候选菜单、未完成比较、此前或当步触发截止分别为 '+ '、'.join(
                 str(reasons[k]) for k in ('initial_credit','final_credit','width','sampled_worlds','root_menu','incomplete_menu','previous_or_current_cutoff'))+' 次。','',
             '| 每题族的新牌序 | 完整配对 | 先协调胜／平／负 | 等题族权重几何分数变化 | 题族聚类 95% 区间 | 同时重抽题族与牌序的 95% 区间 |',
             '|---|---:|---:|---:|---:|---:|']
    for label, result in (('4（预设主分析）',primary),('8（含前 4，扩展）',expanded)):
        n=result['pairs']
        lines.append(f"| {label} | {n} | {result['wins']}/{result['ties']}/{result['losses']} | {fmt(result.get('ratio'))} | {interval_text(result.get('cluster95'))} | {interval_text(result.get('nested95'))} |")
    if primary['complete']:
        lines.extend(['',f"主分析共 {primary['positive']} 对双方均得正分。每题族先取配对对数比分的均值，再对题族等权平均、指数还原。绝对终局分平均差为 {primary['mean_delta']:+,.0f}，基准平均 {primary['mean_base']:,.0f} 分，先协调平均 {primary['mean_first']:,.0f} 分。"])
    lines.extend(['','| 题号／牌序槽／决策下标 | 流派 | 动作（原→先协调） | 共用余额 | 已配对数 | 前 4 局 | 所有已配对 | 胜／平／负 |',
                  '|---|---|---|---:|---:|---:|---:|---:|'])
    for c in cases_out:
        a,b=c['base'],c['first']
        lines.append(f"| {c['key']} | {c['specialty']} | {a[0]} {a[1]} → {b[0]} {b[1]} | {c['bank']} | {c['pairs']} | {fmt(c['primary'])} | {fmt(c['overall'])} | {'/'.join(map(str,c['wtl']))} |")
    lines.extend(['', '## 复现与适用范围','',
                  f"原牌序用原动作触发发布版续行，{true_checks['all']}/{true_checks['tested']} 个局面复现逐步动作、搜索值、预算和终分。公开牌序审计在 {true_checks['pinned']} 个局面检测到需要保持的牌堆端点，{true_checks['flagged']} 个局面含端点放置或重排标记。新牌序的 {2*len(all_rows)} 条续行共用 {summary['cpu_seconds']/60:.1f} 个单核 CPU 分钟（未含重播核对、加载模型、重建状态）。",
                  '', '取样只包括首次分歧时预算与根候选匹配的局面。每个流派、题族和局面样本都很少，区间描述这批样本的不确定性。此处估计换第一步的效果；整场换算法的效果由另一项配对实战测量。这里采用 SDK 的条件抽牌并保留由 16 次探针识别的公开牌堆端点。随机插入导致的部分顺序约束可能无法完全复原。',
                  '', '## English summary', '',
                  f"Forced first-action intervention on {len(cases)} eligible first-divergence states, one per HIF question family. Both alternatives use the same fresh deck, post-action bank, and frozen public FanBudget continuation. The predeclared 4-deck comparison has {primary['pairs']} pairs with a family-weighted geometric change of {fmt(primary.get('ratio'))}. The expanded comparison includes the original four worlds. Results apply to matched eligible forks in this panel.",
                  '', 'Files: `plan.json` (predeclared selection, seeds and estimand), `freeze.json` (source and native kernel digests), `paired.csv` (both scores on every new deck), `summary.json` (full screening and analysis), `rows/` (per-deck continuations and true-deal checks).',''])
    replay_path = HERE/'replay.json'
    if replay_path.exists():
        replay = audit.read(replay_path)
        assert replay['analysis_complete'] and replay['pairs'] == len(all_rows)
        lines.extend(['', '## 官方引擎独立回放', '',
              f"官方规则 67 原始内核复现 {replay['continuations']} 条新牌序轨迹、{replay['legal_steps']:,} 个合法动作和每条终分。两种动作的后续在 {replay['pairs_rejoining']}/{replay['pairs']} 对中曾重新到达完全相同的原生局面、公开观测与决策下标。在 {replay['unforced_steps']:,} 个有选择的后续步骤中，最多 {replay['reuse_unforced_upper_bound']} 步可通过复用同一后续省去；实际可复用还要求当时的预算余额一致。详见 [回放记录](replay.json)。", ''])
    (HERE/'RESULTS.md').write_text('\n'.join(lines))
    print(json.dumps({k: summary[k] for k in ('screening','exclusions_overlapping','selected','primary','expanded','replay')}, ensure_ascii=False))


if __name__=='__main__':
    main()
