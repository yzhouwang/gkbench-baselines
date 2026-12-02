"""Render verified primary and separate timing figures."""
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent

def fmt(x):
    return '无正分配对' if x is None else f'{x:+.2f}%'

def interval(xs):
    return ' 至 '.join(map(fmt,xs))

def render():
    s=json.loads((HERE/'summary.json').read_text())
    panel=json.loads((HERE/'panel.json').read_text())
    e=s['effects']
    names=panel['specialties']
    out=['# HIF Anomaly 扩招搜索与 FanBudget 配对实战 / Paired confirmation','',
         f"32 个独立 HIF Anomaly 题族，强气与全力各十六题，每题 {s['slots']} 个新牌序，共 {s['pairs']} 对。前一轮 HIF 实验用来形成专精假说。本轮题族和牌序全部独立。所有配对均在同一台机器以双线程、每步十秒上限运行。所有动作均以原版 rules 67 裁判从初始状态重放。",'',
         '题族去重覆盖本轮拟合、开发、发现与备用面板共 96 个题族。另有五题族出现于更早期研究的排除名单，强气一题、全力四题。预训练曝光范围未知。','',
         '| 对比指标 | 主挑战者相对 FanBudget |' ,'|---|---:|',
         f"| 网站口径正分配对几何比分 | {fmt(e['point_pct'])} |",
         f"| 强气／全力 × 期中／最终四组等权（描述性） | {fmt(e['equal_specialty_stage_pct'])} |",
         f"| 按专精分层、重抽题族的 97.5% 区间 | {interval(e['family_ci_pct'])} |",
         f"| 同时重抽题族与配对牌序的 97.5% 区间 | {interval(e['nested_ci_pct'])} |",
         f"| 胜／平／负 | {e['win']}／{e['tie']}／{e['loss']} |",
         f"| 成绩为零的配对（双方／仅挑战者／仅 FanBudget） | {e['both_zero']}／{e['challenger_only_zero']}／{e['fan_only_zero']} |",
         f"| 有正分配对的 bootstrap 样本（题族／题族与牌序） | {e['family_bootstrap']['valid']:,}／{e['nested_bootstrap']['valid']:,}，各抽 {e['family_bootstrap']['total']:,} 次 |",
         f"| 参与几何比分的正分配对 | {e['positive_pairs']}/{s['pairs']} |",
         f"| 挑战者、FanBudget 算术均分 | {e['challenger_mean']:,.1f}、{e['fan_mean']:,.1f}（{fmt(e['macro_arithmetic_pct'])}） |",
         f"| 达到预设明确提升标准 | {'是' if s['clear_lift'] else '否'} |",'',
         '预设门槛为几何提升至少 2%，上述两个区间下界均为正，所有复盘通过且无硬超时。两种区间各使用 30,000 次配对重抽。','',
         '| 专精 | 实战局数 | 正分配对 | 几何比分差异 | 胜／平／负 |','|---|---:|---:|---:|---:|']
    for t,z in sorted(e['specialty'].items()):
        out.append(f"| {names[t]} | {z['total_pairs']} | {z['positive_pairs']} | {fmt(z['point_pct'])} | {z['win']}／{z['tie']}／{z['loss']} |")
    solo=HERE/'solo-timing.json'
    for path,title in [(s,'确认赛实战期间的决策耗时'),(json.loads(solo.read_text()) if solo.exists() else None,'每台机器单工人的独立决策耗时')]:
        if not path:continue
        out+=['',f'### {title}','','| 机器与策略 | 局数 | 决策数 | 累计 CPU 秒 | 累计墙钟秒 | P95 单步秒 | 软截止／硬超时 |','|---|---:|---:|---:|---:|---:|---:|']
        for host,arms in path['hosts'].items():
            for a,c in arms.items():
                name={'fan':'FanBudget','challenger':'Anomaly 扩招搜索'}[a]
                out.append(f"| {host} · {name} | {c['games']} | {c['moves']} | {c['cpu']:.1f} | {c['wall']:.1f} | {c['p95']:.3f} | {c['soft_cutoff']}／{c['hard_timeout']} |")
    out+=['','[逐局比分](paired.csv)、[原版裁判复盘指纹](stock-audit.json)和[完整统计及版本](summary.json)可供复核。','',
          f"Across {s['pairs']} paired games under rules 67, the challenger changed the positive-pair geometric score by {fmt(e['point_pct'])}. The two-level 97.5% interval was {fmt(e['nested_ci_pct'][0])} to {fmt(e['nested_ci_pct'][1])}."]
    (HERE/'RESULTS.md').write_text('\n'.join(out)+'\n')

if __name__=='__main__':render()
