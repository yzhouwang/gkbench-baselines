"""Publish the local comparison report after both frozen studies are fully audited."""
from pathlib import Path
import json

S=Path(__file__).resolve().parent
B=S.parent/'gkbench-anomaly-confirm-20261202'
def read(p):return json.loads(p.read_bytes())
def signed(n):return f'{n:+.2f}%'
def ci(x):return ' 至 '.join(map(signed,x))
def table_row(label,doc,level):
    e=doc['effects']
    return f"| {label} | {e['positive_pairs']} / {e['total_pairs']} | {signed(e['point_pct'])} | {ci(e['family_ci_pct'])} | {ci(e['nested_ci_pct'])} | {level} | {e['win']} / {e['tie']} / {e['loss']} |"
def main():
    a=read(S/'match/summary.json');b=read(B/'match/summary.json')
    s=read(B/'sensitivity.json')
    clear=b['clear_lift']
    txt=['# FanBudget 挑战实验', '',
         ('HIF 的 Anomaly 专项通过预设提升门槛。建议 Anomaly 采用专项算法，Sense 与 Logic 沿用原 FanBudget。' if clear else '两次独立整局对照均未通过预先约定的提升门槛。通用基线继续采用 FanBudget。'),
         '', '全部使用 rules 67 的本地练习牌序，每步限时 10 秒，每种算法两个原生线程，同一配对在同一台机器完成。终分由原版裁判从开局逐步复盘。几何比分只统计双方均得正分的同题同牌序，算术均分和胜平负包含全部对局。', '',
         '| 冻结比较 | 正分配对 / 全部配对 | 几何比分差 | 重抽题族 | 重抽题族及牌序 | 区间水平 | 胜 / 平 / 负 |','|---|---:|---:|---:|---:|---:|---:|',
         table_row('全流派 HIF，24 个题族',a,'95%'),table_row('独立 Anomaly HIF，32 个题族',b,'97.5%'), '',
         '全流派候选在 FanBudget 普通双选回合，额外用六个模拟世界提名未入选的合法动作，再在原先的十六个共同牌序上估值。只有估值超过原胜者约 2% 才改选。候选用逐世界 GNRPA 提供路线投票，计算终局分时由共享公共历史协调动作。专项版根据公开偶像卡专精仅对强气、全力启用这条改动。', '',
         '首轮强气与全力的点估计分别为 +9.76% 和 +6.41%。专项是看过这两个数后提出的。因此另取强气、全力各 16 个题族，并给每题另抽 8 个牌序。32 个新题族来自 '+str(s['cards'])+' 张偶像卡、'+str(s['characters'])+' 名角色。专项的推广范围取决于这些 HIF 题族和此次规则版本。', '',
         f"专项算术均分为 {b['effects']['fan_mean']:,.0f} → {b['effects']['challenger_mean']:,.0f}，变化 {signed(b['effects']['macro_arithmetic_pct'])}。在有正分配对的题族中，几何比分较高、相同、较低各 {s['positive_families']}、{s['neutral_families']}、{s['negative_families']} 个；每次去掉一个有正分的题族，整体几何比分变化范围为 {ci(s['omit_one_family_range_pct'])}。", '',
         f"专项的 32 个题族与本轮开发、首轮发现及备用面板的 96 个题族没有重叠。其中 {s['older_overlap_families']} 个出现在更早研究的排除名单。剔除这些题族后共有 {s['excluding_old_positive_pairs']} 对正分，几何比分差为 {signed(s['excluding_old_geo_pct'])}；此项为敏感性分析。", '',
         '首轮独立 LAN 计时覆盖三个事先指定的题族，FanBudget 与通用挑战者分别用 43.30 和 53.48 秒完成所有决策，挑战者墙钟多 23.51%，CPU 多 19.59%。[独立计时](match/SPEED.md)', '',
          '首次分歧有 134 局是换打另一张牌，整局几何比分高 5.39%；41 局是原先喝饮料、改成打牌，整局低 7.29%。这些事后分组包含后续所有决策的影响。由此写出只允许出牌换出牌的原型。开发题族的第一个牌序为 +21.23%（5 胜 3 平）；随后追加同一批 8 个题族的第二个牌序，完整批次为 −5.30%。第二批有 4 份回执在一小时截止后 7–18 秒写完，整批单列为开发诊断。两批均沿用已参与训练的题族。[首次分歧](../gkbench-anomaly-confirm-20261202/first-divergences.json) · [只换牌原型](card_only/challenger.py) · [第一批](card_only/first-seed.json) · [第二批](card_only/second-seed.json)', '',
         'Anomaly 专项另取两题在空闲 LAN 工作站单工人交替复跑，墙钟耗时增加 21.80%，CPU 增加 15.14%。[专项计时](../gkbench-anomaly-confirm-20261202/match/solo-timing.json)', '',
         '| 开发试验 | 观察到的效果 |' ,'|---|---|',
         '| 最后两回合逐牌序严格支配才换招 | 第二开发面板 2 胜 22 平，几何比分 +0.009%。 |',
         '| 最后四回合用独立公开续行筛招 | 第一开发面板 +3.52%，第二面板 −0.78%。[开发实验](../gkbench-fan-validated-20261202/RESULTS.md) |',
         '| 学习公共续行估值来调整双选排名 | 留题族交叉验证 −0.15%，第二开发面板 −0.16%，均为单次换招指标。[训练与筛选](continuation/RESULTS.md) |',
         '| 提名投票提前结束 | 训练局面少搜 10/96 个世界。完整决策墙钟速度比 1.016×，95% 区间 0.960 至 1.065。[速度对照](../gkbench-anomaly-confirm-20261202/acceleration/RESULTS.md) |',
         '', '[全流派比分与回放](match/RESULTS.md) · [专项比分与回放](../gkbench-anomaly-confirm-20261202/match/RESULTS.md) · [专项逐题与角色敏感性](../gkbench-anomaly-confirm-20261202/sensitivity.json) · [专项算法入口](../gkbench-anomaly-confirm-20261202/challenger.py)', '',
         '## English', '',
         f"The universal challenger scored {signed(a['effects']['point_pct'])} against released FanBudget on {a['pairs']} HIF pairs. A separately frozen Anomaly-only policy scored {signed(b['effects']['point_pct'])} on {b['pairs']} new pairs. Its nested 97.5% interval was {ci(b['effects']['nested_ci_pct']).replace(' 至 ',' to ')}. The predeclared threshold required a two-percent gain, both confidence lower bounds above zero, stock replay, and no hard timeouts. All scores are practice results."]
    (S/'RESULTS.md').write_text('\n'.join(txt)+'\n')
if __name__=='__main__':main()
