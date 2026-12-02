"""Check actual order/concurrency and report measured CPU use and game scores."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ARMS = ('fan', 'draw')
NAMES = {'hajime':'初', 'hif':'HIF', 'nia':'NIA', 'idolroad':'偶像之路',
         'u-yzhouwang-723768':'个人集合'}


def read(path):
    return json.loads(path.read_bytes())


def percentage(value):
    return f'{value:+.2f}%'


def interval(ends):
    return ' 至 '.join(percentage(x) for x in ends)


def main():
    summary = read(HERE / 'summary.json')
    prior = read(HERE.parent / 'summary.json')
    schedule = read(HERE / 'schedule.json')
    assert hashlib.sha256((HERE / 'run_pairs.py').read_bytes()).hexdigest() == schedule['runner_sha']
    panel = schedule['schedule']
    checked = read(HERE / 'stock-replay.json')
    rows = list(csv.DictReader((HERE / 'scores.csv').open()))
    assert len(panel) == len(rows) == 31 and len(checked) == 62
    assert {r['id'] for r in rows} == {p['id'] for p in panel}
    assert len(list((HERE / 'receipts').rglob('*.json'))) == 62
    events = []
    diagnostics = {}
    for arm in ARMS:
        assert (HERE / f'{arm}-freeze.json').read_bytes() == (HERE.parent / f'{arm}-freeze.json').read_bytes()
        receipts = [read(HERE / 'receipts/wall' / arm / p['id'] / '0.json') for p in panel]
        assert all(r['threads'] == 2 and r['deal'] == 0 for r in receipts)
        moves = [m for r in receipts for m in r['moves']]
        free = [m for m in moves if m['metrics']['legal_count'] > 1]
        totals = [sum(m['metrics']['policy_cpu_seconds'] for m in r['moves']) for r in receipts]
        old_scores = []
        for p,r in zip(panel,receipts):
            prior_receipt = read(HERE.parent / 'receipts/wall' / arm / p['id'] / '0.json')
            assert (r['id'],r['seed'],r['manifest_sha'],r['scope_sha256']) == (
               prior_receipt['id'],prior_receipt['seed'],prior_receipt['manifest_sha'],prior_receipt['scope_sha256'])
            old_scores.append(prior_receipt['score'])
        diagnostics[arm] = dict(
            total_wall_s=sum(r['total_game_wall'] for r in receipts),
            avg_score=float(np.mean([r['score'] for r in receipts])),
            equal_scores_to_prior=sum(r['score'] == old for r,old in zip(receipts,old_scores)),
            move_overshoots=sum(m['metrics']['policy_cpu_seconds'] > m['metrics']['cpu_allowance'] + 1e-6 for m in moves),
            max_move_over_s=max(max(0,m['metrics']['policy_cpu_seconds'] - m['metrics']['cpu_allowance']) for m in moves),
            game_overshoots=sum(cpu > 25 + 1e-6 for cpu in totals),
            free_moves=len(free), free_wall_percentiles=np.percentile([m['seconds'] for m in free],[50,95,100]).tolist(),
            total_cpu_s=float(np.sum(totals)), guard_moves=sum(m['metrics'].get('cpu_guard',False) for m in free),
            games_with_exhausted_free_moves=sum(any(m['metrics'].get('exhausted_game') and m['metrics']['legal_count']>1
                                                  for m in r['moves']) for r in receipts))
    for p in panel:
        timing=read(HERE/'timing'/(p['id']+'.json'))
        assert [e['arm'] for e in timing] == p['arms']
        assert timing[0]['end_ns'] <= timing[1]['start_ns']
        events += [(timing[0]['start_ns'],1), (timing[1]['end_ns'],-1)]
    active = peak = 0
    for _, change in sorted(events):
        active += change
        peak=max(peak,active)
    assert peak == 2 and active == 0
    duration = (max(t for t,_ in events)-min(t for t,_ in events))/1e9
    # Ratio of sums matches the published total decision-CPU comparison.
    # Resample paired families within collections and retain each collection's size.
    bootstrap = np.random.default_rng(261202813)
    cpu_samples = np.zeros((20000,2))
    for coll in sorted({r['collection'] for r in rows}):
        subset=[r for r in rows if r['collection']==coll]
        costs=np.array([[float(r['fan_cpu']),float(r['draw_cpu'])] for r in subset])
        ids=bootstrap.integers(len(subset),size=(20000,len(subset)))
        cpu_samples += costs[ids].sum(axis=1)
    cpu_interval = (100 * np.quantile(cpu_samples[:,1]/cpu_samples[:,0]-1,[.025,.975])).tolist()
    data=dict(worker_peak=peak,wall_duration_s=duration,
              draws_first=sum(p['arms'][0]=='draw' for p in panel), additional=diagnostics,
              cpu_ratio_interval_pct=cpu_interval)
    (HERE/'timing-summary.json').write_text(json.dumps(data,indent=2)+'\n')
    stats=summary['stats']
    cost=summary['cost']
    lines=['# 同题同牌序交错复跑', '',
        f'五个集合各等权，抽牌估值版相对 FanBudget 的终分几何比为 **{percentage(stats["pct"])}**，95% 分层配对自助区间为 **{interval(stats["ci_pct"])}**。31 个题族各用第一副冻结牌序，抽牌估值版取得 {stats["wins"]} 胜、{stats["ties"]} 平、{stats["losses"]} 负。相对于首次分批计时，此次复用全部相同题目与牌序。两次结果不可合并成 62 个独立牌序。', '',
        '| 指标 | 首次分批 | 交错复跑 |', '|---|---:|---:|',
        f'| 集合等权终分变化 | {percentage(prior["stats"]["pct"])} | {percentage(stats["pct"])} |',
        f'| 95% 分层区间 | {interval(prior["stats"]["ci_pct"])} | {interval(stats["ci_pct"])} |',
        f'| 题族等权终分变化 | {percentage(prior["stats"]["all_families_equal_pct"])} | {percentage(stats["all_families_equal_pct"])} |',
        f'| 决策进程 CPU 用量变化 | {percentage(prior["actual_cpu_pct"])} | {percentage(summary["actual_cpu_pct"])} |','',
        f'本次 CPU 总量比的配对题族自助 95% 区间为 {interval(cpu_interval)}。每次按原集合大小重抽题族，再计算抽牌估值版总 CPU 除以 FanBudget 总 CPU。这个区间只反映题族抽样误差。','',
        '| 集合 | 题族数 | 终分变化 | 95% 区间 |','|---|---:|---:|---:|']
    for name,s in stats['by_collection'].items():
        lines.append(f'| {NAMES[name]} | {s["families"]} | {percentage(s["pct"])} | {interval(s["ci_pct"])} |')
    lines += ['','| 同一 Mac 上实测 | FanBudget | 加抽牌估值 |','|---|---:|---:|']
    metrics = [
        ('决策 CPU 秒', [f'{cost[a]["decision_cpu_s"]:.2f}' for a in ARMS]),
        ('含冷启动的子进程 CPU 秒', [f'{cost[a]["lifetime_child_cpu_s"]:.2f}' for a in ARMS]),
        ('各局墙钟秒数之和', [f'{diagnostics[a]["total_wall_s"]:.2f}' for a in ARMS]),
        ('有选择的决策次数', [diagnostics[a]['free_moves'] for a in ARMS]),
        ('每次有选择决策的墙钟秒 p50 / p95 / max', [' / '.join(f'{x:.3f}' for x in diagnostics[a]['free_wall_percentiles']) for a in ARMS]),
        ('搜索主动截止次数', [cost[a]['cutoff'] for a in ARMS]),
        ('CPU 强制 / 墙钟强制截止次数', [f'{cost[a]["cpu_guard"]} / {cost[a]["wall_guard"]}' for a in ARMS]),
        ('用完本局额度后出现自由选择的对局数', [diagnostics[a]['games_with_exhausted_free_moves'] for a in ARMS]),
        ('实际超过 25 秒上限的对局数', [diagnostics[a]['game_overshoots'] for a in ARMS]),
        ('实际超过单步可用额度的步数 / 最大超出秒数', [f'{diagnostics[a]["move_overshoots"]} / {diagnostics[a]["max_move_over_s"]:.4f}' for a in ARMS]),
        ('单局决策 CPU 秒最大值', [f'{cost[a]["peak_game_cpu"]:.4f}' for a in ARMS]),
        ('单步决策 CPU 秒最大值', [f'{cost[a]["peak_move_cpu"]:.4f}' for a in ARMS]),
        ('各题族原始终分算术平均', [f'{diagnostics[a]["avg_score"]:,.1f}' for a in ARMS]),
        ('终分与首次分批相同的局数', [diagnostics[a]['equal_scores_to_prior'] for a in ARMS])]
    for name,(fan,draw) in metrics:
        lines.append(f'| {name} | {fan} | {draw} |')
    lines += ['',f'两个配对工作进程完成了 62 局，实测并行峰值为 {peak} 对，总墙钟时间为 {duration:.1f} 秒。每个进程在同一题上连续运行两种算法，按预先固定的题族公开哈希交替决定谁先，FanBudget 先运行 16 次，抽牌估值版先运行 15 次。每个算法最多两个策略线程、每局 25 个决策 CPU 秒、每步 1.5 个 CPU 秒和 10 个墙钟秒。落在额度保护区内时使用已登记动作。', '',
        '所有题目、牌序、算法、模型、搜索参数、原生库以及两份输入清单均与首次补充实验一致。62 局全部由规则 67 的独立原版引擎复核合法动作和终分。集合内等权重抽题族，每族一局，20,000 次自助重采样。题族共 31 个、初的题族只有 3 个，集合间差异会明显影响汇总。','',
        '逐局成绩见 [scores.csv](scores.csv)，原版引擎重放记录见 [stock-replay.json](stock-replay.json)，完整调度见 [schedule.json](schedule.json)，成本细项见 [summary.json](summary.json) 和 [timing-summary.json](timing-summary.json)。']
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n')


if __name__=='__main__':
    main()
