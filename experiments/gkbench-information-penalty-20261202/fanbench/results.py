"""Render the sealed direct FanBudget comparison and family-level sensitivity."""
import csv,json,math
from pathlib import Path
from collections import defaultdict
from statistics import mean
HERE=Path(__file__).resolve().parent

def main():
    s=json.loads((HERE/'summary.json').read_bytes());t=s['contrasts'];c=s['cpu'];rows=list(csv.DictReader((HERE/'scores.csv').open()))
    fam=defaultdict(list)
    for r in rows:
        a,b=int(r['priced_score']),int(r['fan_score']);fam[r['family']].append(math.log(a/b))
    effects={f:mean(v) for f,v in fam.items()};drop={f:100*math.expm1(mean(y for g,y in effects.items() if f!=g)) for f in effects}
    w=sum(v>0 for v in effects.values());l=sum(v<0 for v in effects.values())
    (HERE/'family-sensitivity.json').write_text(json.dumps(dict(log_effect_by_family=effects,leave_one_family_out_pct=drop),indent=2)+'\n')
    pct=lambda x:f'{x:+.2f}%'
    lines=['# 原版 FanBudget 内的回收抽牌罚项','',
           f'在五个集合、20 个独立题族、60 个全新自然牌序上，带罚项的 FanBudget 对原版的题族等权几何收益为 **{pct(t["pct"])}**，配对 95% 区间为 **{pct(t["ci_pct"][0])} 至 {pct(t["ci_pct"][1])}**。60 个牌序中 {t["wins"]} 胜、{t["ties"]} 平、{t["losses"]} 负，算术均分变化 {t["raw_mean_delta"]:+,.1f}。样本区间仍覆盖实质损失和收益。','',
           '| 集合 | 配对开局 | 题族等权终分变化 |','|---|---:|---:|']
    for name,x in t['by_collection_pct'].items():lines.append(f'| {name} | 12 | {pct(x)} |')
    lines+=['',f'每个集合仅四个题族。20 族中有 {w} 族均值为正，{l} 族为负。分别删掉一个题族，在剩余 19 族等权时，点估计介于 {pct(min(drop.values()))} 和 {pct(max(drop.values()))}。这项诊断使用同一批开局，仅供判断结果对家族选择的敏感度。[题族数据](family-sensitivity.json)','',
            '| 同一台 LAN 工作站 | 原版 FanBudget | 开启罚项 |','|---|---:|---:|',
            f'| 整局选招进程 CPU 合计 | {c["fan"]["decision_cpu_s"]:,.2f} 秒 | {c["priced"]["decision_cpu_s"]:,.2f} 秒 |',
            f'| 每局选招 CPU | {c["fan"]["mean_decision_cpu_per_game_s"]:.2f} 秒 | {c["priced"]["mean_decision_cpu_per_game_s"]:.2f} 秒 |',
            f'| 非必选决策墙钟 P95 | {c["fan"]["per_free_wall_p50_p95_max_s"][1]:.2f} 秒 | {c["priced"]["per_free_wall_p50_p95_max_s"][1]:.2f} 秒 |','',
            f'两方各有两个搜索线程和十秒决策限制，使用同一 Linux 引擎。60 局策略 CPU 的相对变化为 {pct(s["elapsed_cpu_pct"])}。所有局都曾出现选招分歧，后续局面随之变化。两批并发调度分别使用八个和六个进程，部分时间重叠；同屏开发计时见 [开发一致性和计时](../fan/)。正式局均无软截止、硬超时或失败。','',
            f'五集合各四题族、每族三个新种子。面板排除了全部 24 个拟合题族、首个罚项面板十个题族和此前两组重规划面板。以集合内题族、族内牌序分层重抽 20,000 次。Mac 上的原版 rules 67 引擎重放 {s["verified_games"]} 局、{s["verified_moves"]:,} 个动作，所有终分一致。批次仅限练习。[抽样和协议](design.md) · [逐局分数](scores.csv) · [统计汇总](summary.json) · [裁判复核](stock-replay.json)','',
            '## English','',
            f'On 60 fresh paired natural games in 20 families, adding the centered recycle price directly to FanBudget changed the family-weighted geometric terminal score by {pct(t["pct"])} (95% interval {pct(t["ci_pct"][0])} to {pct(t["ci_pct"][1])}). The process CPU change was {pct(s["elapsed_cpu_pct"])}. All 120 games replayed on a separate stock rules-67 library.']
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':main()
