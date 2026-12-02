# 六世界提名提前停止 / Early stopping for six-world nomination

六个固定搜索世界按原顺序每两票结算一次。候选的提名门槛是两票或四票，由冻结的模型打分决定。平票依次比较模型预测分、原候选顺序。

当前已有合格胜者时，把剩余选票全部投给一个竞争者，得到它对当前胜者最有利的情况。如果每个竞争者都无法翻盘，当前胜者已经确定。当前尚无合格候选时，只有所有候选加上剩余票仍达不到各自的门槛，才可直接返回无提名。原策略允许选票投给名单之外的动作。

穷举覆盖 340 种模型分值和门槛组合、84,960 个票数前缀、704,624 个后续票数组合。对一到四个外部候选，能否提前确定及最终提名均与独立穷举一致。这个判断保留最终提名；提前结束时只能报告该时点的已知票数。

| 单线程，交替两遍 | 原版 | 提前停止 | 墙钟速度比（按 8 个题族重抽 95% 区间） |
|---|---:|---:|---:|
| 16 个局面的提名流程 | 2.426 秒 | 2.267 秒 | 1.070×（0.959–1.185） |
| 8 个局面的完整决策 | 14.608 秒 | 14.378 秒 | 1.016×（0.960–1.065） |

八个训练侧 Anomaly 题族各使用一个固定练习牌序。每个题族从普通预算决策中事先按位置取首、中、末三处，并保留有外部候选的局面。16 个有效局面中一个用两票，三个用四票，十二个用六票。单遍提名阶段共用 86 次世界搜索，原版为 96 次。两遍提名 CPU 时间由 2.376 变为 2.216 秒。完整决策的 CPU 时间由 14.063 变为 14.100 秒。

八个完整决策提名、首招和所有已评根动作分数保持一致。单线程无截止时间的这组计时支持降低提名成本；整步计时区间仍包含 1。每步有墙钟期限时，节省时间可能改变后续动作评估能否在限时内完成。正式确认所用策略及其计时代码保持原始冻结版本。

The rule certifies when the remaining votes cannot change the nominee, including the no-nominee case. All measured root actions and scores agreed. Timings cover eight training families on one CPU thread with an untimed decision budget. The sample shows a reduction in nomination work. Whole-decision speedup remains uncertain.

[提前停止代码](votes.py) · [穷举结果](exhaustive.json) · [训练局面与原始计时](training.json) · [计时汇总](summary.json)
