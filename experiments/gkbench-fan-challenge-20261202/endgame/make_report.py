"""Write a concise report after every paired game and independent replay is complete."""
import json
from pathlib import Path
from statistics import fmean
HERE=Path(__file__).resolve().parent

def main():
    data=json.loads((HERE/'report.json').read_bytes())
    lines=['# 终盘公开续行 / Public endgame planning','',
           '开发集固定为 24 个题族，每题两个练习牌序。每组重放历史 FanBudget 的共同前缀，恢复当时的预算余额，再从算法首次生效的回合重新执行到终局。每个新结果都用原版规则 67 引擎从第一招复演。所有新分数都是完整终局分。','',
           '| 候选 | 完整配对 | 几何比分变化 | 题族与牌序重抽 95% 区间 | 胜 / 平 / 负 | 改招 / 可评决策 | 最慢决策 |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for arm,name in [('training','两回合样本均值'),('training-robust','两回合逐世界支配'),('training-guarded','四回合公开续行验证')]:
        d=data[arm]; ci=d['resample_95_pct']; m=d['mechanism']
        lines.append(f"| {name} | {d['pairs']} | {d['geo_pct']:+.3f}% | {ci[0]:+.2f}% 至 {ci[1]:+.2f}% | {d['win']} / {d['tie']} / {d['loss']} | {m['changed']} / {m['eligible']} | {d['suffix_seconds']['max']:.2f} 秒 |")
    lines+=['','前两版在最后两个回合枚举每一个合法动作，并要求同一公开历史使用同一后续动作。第一版取有限样本中的最高均分。第二版要求候选方案在全部 24 个模拟世界里都能达到或超过 FanBudget 首招即使知道该世界未来也能拿到的最佳分数，且至少有一个世界能超过。这个逐世界判断仅覆盖搜索所抽取的牌序。','',
           '四回合版本先用 16 个成对模拟世界对所有首招做 GNRPA 公共历史搜索，再用 16 个新独立牌序比较提名与 FanBudget 首招。两边随后执行相同的冻结 UINet 策略，逐步只接收公开画面。两种估值均偏向新动作时才换招。截止前无法完成比较则保留 FanBudget。在先导版本出现一次超过十秒后，将内部预留时间增加至 1.5 秒，并重新运行整个开发集。先导版的部分结果不纳入表中。','']
    verified=data['training-guarded']
    lines += [f"四回合版本的算术平均终分从 {verified['avg_baseline']:,.0f} 变为 {verified['avg_score']:,.0f}。网站口径的正向点估计主要来自两局原分较低的大幅提升。去掉最大的两局后，剩余 46 局的几何比分变化为 +0.23%。新提名和 FanBudget 分歧 88 次，独立公开验证完成 53 次，其中 29 次换招，其余 35 次验证用尽预留预算。", '']
    examples=json.loads((HERE/'examples.json').read_bytes())
    lines += ['| 题目与牌序槽 | 首次改招（FanBudget → 新算法） | 两个终局分 | 变化 |','|---|---|---:|---:|']
    for x in examples:
        a=x['trace']['FanBudget'][0]; b=x['trace']['Validated'][0]
        lines.append(f"| {x['qid']} · {x['slot']} | 第 {a['turn']} 回合 {a['name']} → {b['name']} | {x['fan']:,} → {x['challenger']:,} | {x['gain_percent']:+.2f}% |")
    lines+=['','区间对题族有放回抽样，再在每个抽中的题族内对牌序有放回抽样，共 10,000 次。开发集曾用于算法选择。比较集的首要证据应来自独立题族。','',
            'The first two policies exhaustively solve the final two turns on a finite sample of deals. The first accepts the highest public-plan mean. The second requires a single public plan to dominate a clairvoyant continuation of the baseline root on every sampled deal. The four-turn policy nominates an all-action search winner and checks it against the baseline move with independent, executable public continuations.','',
            '[源码与依赖摘要](guarded-freeze.json) · [逐局记录](training-guarded) · [独立引擎复演与统计](report.json) · [完整分歧路线](examples.json)']
    if (HERE/'timing-validated_guarded.json').exists():
        lines += ['', '| 同机交替计时，6 个流派各一个训练局面 | FanBudget | 四回合公开续行验证 |','|---|---:|---:|']
        rows=json.loads((HERE/'timing-validated_guarded.json').read_bytes())
        for field,label in [('seconds','平均墙钟秒'),('cpu','平均 CPU 秒')]:
            vals=[fmean(x[field] for x in rows if x['arm']==k) for k in ('fan','alt')]
            lines.append(f'| {label} | {vals[0]:.3f} | {vals[1]:.3f} |')
        lines+=['','每个局面交替执行两遍。计时包含真实规划与推理，网络和引擎均已加载。[独立计时](timing-validated_guarded.json)']
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':main()
