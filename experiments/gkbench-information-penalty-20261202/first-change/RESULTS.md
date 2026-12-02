# 固定后续打法后的首次改选

在首轮全部 20 副自然开局中，分别运行 16 世界 GNRPA 开罚、关罚策略。两种策略在每一局都至少一次作出不同选择。在第一次出现分歧的公共局面复制裁判状态，各自强制执行其中一招，之后两边都由原版 FanBudget 续打到终局，预算银行从零起步，每步上限十秒、两线程。

| 用于续打的牌序 | 配对数 | 开罚选招的终分变化 | 95% 区间 | 胜 / 平 / 负 |
|---|---:|---:|---:|---:|
| 每个局面实际发到的原牌序 | 20 | +15.48% | +3.98% 至 +28.46% | 13 / 4 / 3 |
| 每个局面另抽四个条件牌序 | 80 | +2.82% | −8.20% 至 +17.15% | 34 / 18 / 28 |

统计量为配对终分加一后的对数差，按题族等权后换算成百分比。95% 区间固定五个集合，在各集合内重抽题族，再重抽同族开局和同一画面的后缀。实际牌序每个局面只有一次观测。条件重采样未在这些画面检测到固定置顶或置底牌，仍可能遗漏随机插牌产生的排序信息。两行共享 20 个公共局面，终局收益的差异可能来自牌序抽样。这个诊断仅衡量第一次改选交给同一续行后的效果；算法全局比较另用各自从头打到终局的成绩。

全部 100 个分叉、两种强制首选共 4,795 着均通过原版裁判重放。两边续行均无软截止、硬超时。[统计与裁判记录](summary.json) · [干预代码](../intervention.py) · [实验设计](../protocol.md)

## English

For each of the 20 pilot games, the two 16-world policies first reached the same public history and chose different actions. Both actions were then followed by the same released FanBudget policy. The original natural suffix favored the action chosen with pricing by 15.48% (95% interval +3.98% to +28.46%). Four fresh conditional suffixes per screen gave +2.82% (−8.20% to +17.15%). These are first-action comparisons with a common continuation. Full games and the independent replication have separate estimates.
