"""Audit both scorers on the stock rules-67 library and report the sealed panel."""
import argparse
import csv
import hashlib
import itertools
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean, median

from run_match import HERE, PANEL, PANEL_SHA, WS, freeze, gkms, read, runner
from gkbench import engine
from gkbench.referee import Referee


def relative(path):
    return str(path.relative_to(HERE))


def canonical_hash(obj):
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode()).hexdigest()


def wtl(rows):
    return [sum(x['first'] > x['base'] for x in rows),
            sum(x['first'] == x['base'] for x in rows),
            sum(x['first'] < x['base'] for x in rows)]


def positive_logs(rows):
    return [math.log(d['first']/d['base']) for d in rows if min(d['first'], d['base']) > 0]


def geometric(rows):
    values = positive_logs(rows)
    return math.expm1(fmean(values)) if values else None


def cluster_interval(rows):
    # Within each specialty, all four ordered draws of two families are equiprobable.
    # Keeping each family's two deals intact yields the exact 4^6 bootstrap support.
    groups = defaultdict(lambda: defaultdict(list))
    for r in rows:
        groups[r['specialty']][r['family']].append(r)
    options = []
    for families in groups.values():
        assert len(families) == 2 and all(len(v) == 2 for v in families.values())
        options.append(list(itertools.product(families.values(), repeat=2)))
    support = []
    for sample in itertools.product(*options):
        value = geometric([d for draws in sample for family in draws for d in family])
        if value is not None:
            support.append(value)
    support.sort()
    interval = [support[math.ceil(p * len(support)) - 1] for p in (.025, .975)]
    return interval, len(support)


def two_level_sensitivity(rows):
    """Supplementary interval resampling both families and their two measured deals."""
    groups = defaultdict(lambda: defaultdict(list))
    for d in rows:
        groups[d['specialty']][d['family']].append(d)
    by_type = [list(families.values()) for families in groups.values()]
    rng = random.Random(20261202)
    estimates = []
    for _ in range(50000):
        draws = []
        for families in by_type:
            for _ in range(2):
                family = rng.choice(families)
                draws.extend((rng.choice(family), rng.choice(family)))
        estimates.append(geometric(draws))
    return [sorted(estimates)[i] for i in (1249,48749)]


def receipt(arm, q, slot):
    return HERE/'receipts'/'wall'/arm/q['id']/f'{slot}.json'


def replay(path, doc, q, deal, fork):
    assert doc['id'] == q['id'] and doc['deal'] == deal and doc['seed'] == q['seeds'][deal]
    assert doc['finished'] and doc['replay_verified'] and doc['scope_sha256'] == PANEL_SHA
    assert doc['threads'] == 2 and doc['mode'] == 'wall' and doc['set'] == 'hif'
    question = runner.P3/'questions'/(q['id']+'.json')
    assert runner.sha(question) == q['sha256']
    ref = Referee(read(question), doc['seed'])
    fork_hash = None
    for j, m in enumerate(doc['moves']):
        assert not ref.finished and tuple(m['action']) in ref.legal(), (path, j, m['action'])
        if j == fork:
            fork_hash = canonical_hash(ref.obs())
        ref.step(m['action'])
    assert ref.finished and ref.score == doc['score'], (path, ref.score, doc['score'])
    return dict(receipt=relative(path), receipt_sha256=runner.sha(path), seed=doc['seed'],
                score=ref.score, legal_moves=ref.decisions, stock_verified=True,
                fork_screen_sha256=fork_hash)


WORK_KEYS = ['native_searches', 'native_expansions', 'native_rollouts', 'native_elapsed_seconds_sum',
             'native_prep_seconds_sum', 'policy_cpu_seconds', 'world_actions', 'public_steps',
             'first_conflicts', 'completed_first_comparisons', 'first_flips', 'first_strict_flips',
             'cutoff', 'hard_timeout', 'early_stop', 'search_fallbacks', 'fallback_steps',
             'shadow_root_changed', 'shadow_comparable']


def costs(documents):
    moves = [m for row in documents for m in row['moves']]
    counters = {k:sum(m['metrics'].get(k,0) for m in moves) for k in WORK_KEYS}
    if not moves:
        return counters
    seconds = sorted(m['seconds'] for m in moves)
    comparable = [m['metrics'] for m in moves if m['metrics'].get('shadow_comparable')]
    counters.update(games=len(documents), decisions=len(moves),
                    nonforced=sum(not m['metrics'].get('forced') for m in moves),
                    decision_wall_seconds=sum(seconds), median_move_seconds=median(seconds),
                    p95_move_seconds=seconds[math.ceil(.95*len(seconds))-1], max_move_seconds=seconds[-1],
                    comparable_shadow_root_flips=sum(m['shadow_root_changed'] for m in comparable),
                    gate_differences=sum(m['metrics'].get('shadow_gate_matches',True) is False for m in moves))
    return counters


def first_difference(base, first):
    for i, (x, y) in enumerate(zip(base['moves'], first['moves'])):
        if x['action'] != y['action']:
            return i
    assert len(base['moves']) == len(first['moves']) and base['score'] == first['score']
    return None


def describe_fork(q, slot, first, base, i, public_hash):
    x, y = [doc['moves'][i] for doc in (base, first)]
    a, b = x['metrics'], y['metrics']
    return dict(id=q['id'], family=q['family'], specialty=q['specialty'], slot=slot,
                seed=q['seeds'][slot], decision_index=i, public_screen_sha256=public_hash,
                base_receipt=relative(receipt('base',q,slot)), first_receipt=relative(receipt('first',q,slot)),
                base_action=x['action'], first_action=y['action'], same_root_actions=(
                    [r[0] for r in a.get('root_values',[])] == [r[0] for r in b.get('root_values',[])]),
                initial_credit=[m.get('initial_credit') for m in (a,b)],
                sampled_worlds=[m.get('sampled_worlds') for m in (a,b)],
                evidence_raw_same=(a.get('root_values') == b.get('shadow_root_values')),
                legal_count=[m.get('legal_count') for m in (a,b)],
                base_root_values=a.get('root_values'), first_root_values=b.get('root_values'),
                first_shadow_values=b.get('shadow_root_values'), first_shadow_action=b.get('shadow_action'),
                shadow_comparable=b.get('shadow_comparable'), first_flips=b.get('first_flips'),
                cutoff=[bool(m.get('cutoff') or m.get('hard_timeout')) for m in (a,b)])


def original_parity(qmap):
    out = []
    for path in sorted((HERE/'published-check/receipts').rglob('*.json')):
        doc=read(path)
        q, k = qmap[doc['id']], doc['deal']
        base=read(receipt('base',q,k))
        assert doc['policy_manifest_sha256'] == runner.sha(HERE/'published-check/freeze-base.json')
        row = replay(path,doc,q,k,None)
        keys = ['root_values','sampled_worlds','initial_credit','final_credit','native_searches',
                'native_expansions','native_rollouts','world_actions','width','early_stop','cutoff']
        mismatches=Counter()
        for x,y in zip(doc['moves'],base['moves']):
            if x['action'] != y['action']: mismatches['action']+=1
            for field in keys:
                if x['metrics'].get(field,0) != y['metrics'].get(field,0):mismatches[field]+=1
        if len(doc['moves']) != len(base['moves']):mismatches['length']=1
        if doc['score'] != base['score']:mismatches['score']=1
        row.update(baseline_comparator=relative(receipt('base',q,k)), mismatches=dict(mismatches))
        out.append(row)
    return out


def report(partial=False):
    panel=read(PANEL)
    assert runner.sha(PANEL)==PANEL_SHA
    manifest={a:runner.sha(freeze(a)) for a in ('base','first')}
    engine.setup()
    native=Path(engine.native()[0].lib._name).resolve()
    assert native==(gkms/'GakumasCLI/native/build/libgkmscore.dylib').resolve()
    assert engine.provenance()['rules_version']==67
    docs=defaultdict(list)
    audits, pairs, forks, by_family=[],[],[],[]
    for q in panel['questions']:
        family=[]
        for k in range(2):
            files={a:receipt(a,q,k) for a in manifest}
            if partial and not all(p.exists() for p in files.values()):continue
            ds={a:read(p) for a,p in files.items()}
            idx=first_difference(ds['base'],ds['first'])
            local={}
            for a,d in ds.items():
                assert d['policy_manifest_sha256']==manifest[a]
                local[a]=replay(files[a],d,q,k,idx)
                audits.append(local[a]);docs[a].append(d)
            if idx is not None:
                assert local['base']['fork_screen_sha256']==local['first']['fork_screen_sha256']
                forks.append(describe_fork(q,k,ds['first'],ds['base'],idx,local['base']['fork_screen_sha256']))
            r={key:q[key] for key in ['id','family','specialty','collection','character_name']}
            r.update(slot=k,seed=q['seeds'][k],base=ds['base']['score'],first=ds['first']['score'],
                     first_divergence=idx)
            pairs.append(r);family.append(r)
        if family:
            by_family.append(dict(id=q['id'],family=q['family'],specialty=q['specialty'],
                                  base=fmean([f['base'] for f in family]),first=fmean([f['first'] for f in family]),
                                  paired_geometric=geometric(family), wtl=wtl(family)))
    if partial:
        print(json.dumps(dict(audited=len(pairs),forks=len(forks),checked=len(audits))))
        return
    assert len(pairs)==24 and len(audits)==48
    assert all(d['kernel_sha256'] != runner.sha(native) for a in docs.values() for d in a)
    parity=original_parity({q['id']:q for q in panel['questions']})
    assert len(parity)==3
    audit=dict(independent_stock=runner.sha(native),stock_path=str(native),
               sdk=read(HERE/'freeze-base.json')['sdk'],game_engine=read(HERE/'freeze-base.json')['engine'],
               rules=67,paired_audits=audits,direct_published_fanbudget_parity_checks=parity)
    runner.write(HERE/'replay-audit.json',audit)
    runner.write(HERE/'first-divergences.json',forks)
    ci,support=cluster_interval(pairs)
    base,first=(fmean(r[a] for r in pairs) for a in ('base','first'))
    summary=dict(paired=len(pairs),positive_pairs=len(positive_logs(pairs)),excluded_zero_pairs=len(pairs)-len(positive_logs(pairs)),
                 paired_geometric=geometric(pairs),stratified_family_95=ci,bootstrap_support=support,
                 supplemental_two_level_95=two_level_sensitivity(pairs),
                 question_pooled_geometric=geometric(by_family),base_mean=base,first_mean=first,arithmetic_change=first/base-1,
                 wtl=wtl(pairs),question_wtl=wtl(by_family),common_state_forks=len(forks),
                 fork_shadow_matches_baseline=sum(d['first_shadow_action']==d['base_action'] for d in forks),
                 fork_shadow_vectors_match_baseline=sum(d['evidence_raw_same'] for d in forks),
                 costs={a:costs(ds) for a,ds in docs.items()},by_question=by_family,
                 by_specialty={typ:dict(name=name,paired_geometric=geometric([r for r in pairs if r['specialty']==typ]),
                                 wtl=wtl([r for r in pairs if r['specialty']==typ]))
                               for typ,name in panel['specialties'].items()},
                 leave_one_family_out={f['id']:geometric([d for d in pairs if d['family']!=f['family']]) for f in by_family},
                 stock_legal_moves=sum(m['legal_moves'] for m in audits),
                 direct_published_parity={relative_path['receipt']:relative_path['mismatches'] for relative_path in parity},
                 panel_sha256=PANEL_SHA,source_sha256=manifest)
    runner.write(HERE/'summary.json',summary)
    with (HERE/'scores.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f, fieldnames=list(pairs[0]));writer.writeheader();writer.writerows(pairs)
    markdown(summary)
    print(json.dumps({k:v for k,v in summary.items() if k not in ('costs','by_question')}))


def markdown(s):
    pct=lambda x:f'{x:+.2%}'
    b,f=s['costs']['base'],s['costs']['first']
    lo,hi=s['stratified_family_95']
    lines=['# HIF 首次分歧协调的配对练习赛','',
           f"12 个卡组家族、六种专精、每家族两个独立练习牌序。挑战方的同题同牌序终局几何比为 **{pct(s['paired_geometric'])}**，按专精分层、整家族重抽的探索性 95% 区间为 **{pct(lo)} 至 {pct(hi)}**。{s['positive_pairs']} 对可计入网站口径，零分剔除 {s['excluded_zero_pairs']} 对。胜／平／负为 {'／'.join(map(str,s['wtl']))}。",'',
           f"原版与挑战方的算术均分分别为 {s['base_mean']:,.1f} 与 {s['first_mean']:,.1f}（{pct(s['arithmetic_change'])}）。先对每题两局取算术均分、再跨题取几何比，结果为 {pct(s['question_pooled_geometric'])}。",'',
           '| 题目 | 专精 | 原版均分 | 挑战方均分 | 配对几何差 | 胜平负 |','|---|---|---:|---:|---:|---|']
    for r in s['by_question']:
        lines.append(f"| {r['id']} | {s['by_specialty'][r['specialty']]['name']} | {r['base']:,.0f} | {r['first']:,.0f} | {pct(r['paired_geometric'])} | {'/'.join(map(str,r['wtl']))} |")
    sensitivity = s['supplemental_two_level_95']
    exclusions = s['leave_one_family_out'].values()
    lines.extend(['',f"补充敏感性检验：同时重抽家族和家族内牌序的 95% 区间为 {pct(sensitivity[0])} 至 {pct(sensitivity[1])}（50,000 次）。逐次去掉一个家族的点估计为 {pct(min(exclusions))} 至 {pct(max(exclusions))}。",'','| 专精（每项四局） | 配对几何差 | 胜平负 |','|---|---:|---|'])
    for sp in s['by_specialty'].values():
        lines.append(f"| {sp['name']} | {pct(sp['paired_geometric'])} | {'/'.join(map(str,sp['wtl']))} |")
    lines.extend(['','## 计算量与核查','',
                  '| 指标 | 原版 | 挑战方 |','|---|---:|---:|'])
    for label,key,digits in [('决策数','decisions',0),('非强制决策数','nonforced',0),('决策墙钟之和（秒）','decision_wall_seconds',2),
                             ('进程 CPU 秒数','policy_cpu_seconds',2),('决策时长中位数（秒）','median_move_seconds',3),
                             ('决策时长 P95（秒）','p95_move_seconds',3),('最慢决策（秒）','max_move_seconds',3),
                             ('原生搜索调用','native_searches',0),('原生扩展','native_expansions',0),
                             ('原生 rollout','native_rollouts',0),('原生备用路径','search_fallbacks',0),
                             ('软截止／未完成','cutoff',0),('硬截止','hard_timeout',0)]:
        lines.append(f"| {label} | {b[key]:,.{digits}f} | {f[key]:,.{digits}f} |")
    mismatches=sum(bool(v) for v in s['direct_published_parity'].values())
    lines.extend(['',f"挑战方完整比较 {f['completed_first_comparisons']:,} 个首次内部冲突，其中 {f['first_flips']:,} 次改选（{f['first_strict_flips']:,} 次严格提高内部目标）。在 {f['shadow_comparable']:,} 个没有截断且低熵门一致的挑战方决策中，重用同批搜索的原版顺序会选出不同根动作 {f['comparable_shadow_root_flips']:,} 次。两条真实轨迹首次在同一公开观察上选出不同动作的有 {s['common_state_forks']} 局；其中 {s['fork_shadow_matches_baseline']} 局挑战方的原版顺序影子动作与真实对照一致，{s['fork_shadow_vectors_match_baseline']} 局影子原始分向量也一致。详见 [首次分歧凭证](first-divergences.json)。",'',
                  f"独立 stock 规则 67 引擎回放了 48 条轨迹、{s['stock_legal_moves']:,} 个合法动作并核对终局分。另取三个牌序直接运行固定提交的原版，与计量对照逐步比较动作、根估值、原生扩展数、预算、截止和最后得分，出现任一差异的局数为 {mismatches}。见 [回放审核](replay-audit.json)。",'',
                  '每臂在单独进程独立走完整局，不共享另一臂的模拟或计时。Mac 上最多三局并发，每局两线程，每步十秒。决策墙钟包括公开观测下的世界导出与进程间通信，排除启动和回放；进程 CPU 时间为算法计量。题族数限制了区间精度。两个家族与较早的专项筛查重合，两个出现在早期 HIF 核心列表中。神经先验预训练题库未知。完整入选规则见 [冻结面板](panel.json)。','',
                  '## English','',f"On 24 paired HIF practice deals across 12 deck families and six specialties, the first-conflict backup changed the geometric score ratio by {pct(s['paired_geometric'])} (family-clustered exploratory 95% interval {pct(lo)} to {pct(hi)}). Each arm used two threads and ten seconds per decision. See [paired deal scores](scores.csv) and [machine-readable summary](summary.json)."])
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--partial',action='store_true')
    report(ap.parse_args().partial)
