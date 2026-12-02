"""Render verified score and measured CPU of the two-arm calibration experiment."""
from collections import defaultdict
import csv,json,math
from pathlib import Path
from statistics import mean

HERE=Path(__file__).resolve().parent
COLLECTIONS={'hajime':'初','hif':'HIF','nia':'NIA','idolroad':'偶像之路','u-yzhouwang-723768':'自建集合'}

def pct(value): return f'{value:+.2f}%'

def main():
    s=json.loads((HERE/'summary.json').read_bytes())
    r=s['contrasts'];t=s['cpu'];by_fam=defaultdict(list);raw=list(csv.DictReader((HERE/'scores.csv').open()))
    for row in raw:
        if row['fan_score'] and row['priced_score']:
            a,b=int(row['priced_score']),int(row['fan_score'])
            if a>0 and b>0:by_fam[row['family']].append(math.log(a/b))
    effects={f:mean(v) for f,v in by_fam.items()};famw=sum(v>0 for v in effects.values());famall=len(effects);famt=sum(v==0 for v in effects.values())
    lines=['# 校准罚项的独立题族确认','',
        f'在与前次校准对局、卡权拟合、倍率校准均无交集的 25 个题族中，每族使用四个全新自然牌序，校准罚项对原版 FanBudget 的题族等权几何分数变化为 **{pct(r["pct"])}**，95% 配对区间为 **{pct(r["ci_pct"][0])} 至 {pct(r["ci_pct"][1])}**。{r["complete_pairs"]} 对完整对局中 {r["wins"]} 胜、{r["ties"]} 平、{r["losses"]} 负。每局算术均分差为 {r["raw_mean_delta"]:+,.1f} 分。','',
        '| 集合 | 题族 | 配对开局 | 终分几何比变化 |','|---|---:|---:|---:|']
    for coll,x in r['by_collection_pct'].items():
        count=sum(1 for row in raw if row['collection']==coll and row['fan_score'] and row['priced_score'])
        lines.append(f'| {COLLECTIONS[coll]} | 5 | {count} | {pct(x)} |')
    lines+=['',f'{famall} 个题族中，{famw} 族终分几何均值提高、{famt} 族持平、{famall-famw-famt} 族降低。每族四副牌，集合分项只作描述。全部 {r["positive_pairs"]} 个正分数配对进入几何比估计。','',
        '| 同一台工作站 | 原版 FanBudget | 校准罚项 |','|---|---:|---:|',
        f'| 整局选招 CPU 合计（秒） | {t["fan"]["decision_cpu_s"]:,.2f} | {t["priced"]["decision_cpu_s"]:,.2f} |',
        f'| 每局选招 CPU（秒） | {t["fan"]["mean_decision_cpu_per_game_s"]:.2f} | {t["priced"]["mean_decision_cpu_per_game_s"]:.2f} |',
        f'| 非必选决策 P95 墙钟（秒） | {t["fan"]["per_free_wall_p50_p95_max_s"][1]:.2f} | {t["priced"]["per_free_wall_p50_p95_max_s"][1]:.2f} |','',
        f'CPU 相对变化为 {pct(s["elapsed_cpu_pct"])}。两臂同时在同一工作站测试，每臂六个游戏进程，每局两个策略线程，每步十秒。两臂合计 {t["fan"]["soft"]+t["priced"]["soft"]} 次软截止，{t["fan"]["hard"]+t["priced"]["hard"]} 次硬超时。原版 rules 67 裁判重放了 {s["verified_games"]} 局、{s["verified_moves"]:,} 个动作，{len(s["failures"])} 局运行失败。[逐局分数](scores.csv) · [统计汇总](summary.json) · [裁判复核](stock-replay.json)','',
        '罚项倍率固定为 0.12203969855314946，来自与评测家族不相交的十个开发家族、960 局 UINet 固定公开策略。它使这些开发数据的题族归一化样本方差最小；实际决策翻盘能力由完整对局独立衡量。其他算子与牌权均继承现有 FanPriceOn。25 个题族覆盖五集合，每集合五个。另有 6 族曾入选早期其他研究面板（包含 1 个纯 P3 首轮题族），其余 19 族没有在扫描到的定向面板中出现。两个入选的初家族曾用于验证 0/1 倍率接线和逐路线重放，未用于拟合倍率。前一份清单误用开发家族表，发现重叠后在未读取终分时隔离并停跑。本次仅替换受影响的两个家族，全部轨迹在修正面板下重新生成。本批是在看到此前 70 个配对开局结果后另行封存。区间通过集合内抽题族、族内抽配对牌序的 20,000 次分层重抽获得。本实验测量新题族的新开局。[冻结设计](design.md) · [面板](panel.json) · [尺度接线核查](../calibrated/gate.json)','',
        '## English','',
        f'On {r["complete_pairs"]} paired fresh natural deals from 25 families disjoint from training, price calibration and the previous 70-game panel, calibrated pricing changed FanBudget’s family-weighted geometric score by {pct(r["pct"])} (paired 95% interval {pct(r["ci_pct"][0])} to {pct(r["ci_pct"][1])}). Decision CPU changed by {pct(s["elapsed_cpu_pct"])}. The coefficient was learned on 960 fixed-public-policy development games in ten separate families. The original rules-67 referee independently replayed {s["verified_games"]} games.']
    sensitivity=json.loads((HERE/'influence.json').read_bytes())
    large=sensitivity['extreme_fresh_games'][-1]
    lines[lines.index('## English'):lines.index('## English')] = [
        f'事后检查中，分数比最高的一副 {COLLECTIONS[large["collection"]]} 牌序（{large["question"]}，seed {large["seed"]}）从 {large["raw"][1]:,} 分增至 {large["raw"][0]:,} 分，约 {large["ratio"]:.1f} 倍。保留家族中的另外三局并维持五个集合等权，去掉这一个开局后的点估计为 {pct(large["without_pair_pct"])}；去掉整个家族后为 {pct(large["without_family_pct"])}。100 个配对终分比的中位变化为 {pct(sensitivity["paired_median_ratio_delta_pct"])}。该局已通过独立裁判复盘并保留在主结果中。[敏感性分析](influence.json)','']
    (HERE/'RESULTS.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__': main()
