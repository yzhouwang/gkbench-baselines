# 原版 FanBudget 内的回收抽牌罚项

在五个集合、20 个独立题族、60 个全新自然牌序上，带罚项的 FanBudget 对原版的题族等权几何收益为 **+2.75%**，配对 95% 区间为 **-9.24% 至 +15.57%**。60 个牌序中 28 胜、5 平、27 负，算术均分变化 +41,774.7。样本区间仍覆盖实质损失和收益。

| 集合 | 配对开局 | 题族等权终分变化 |
|---|---:|---:|
| hajime | 12 | -3.16% |
| u-yzhouwang-723768 | 12 | -10.24% |
| nia | 12 | +26.36% |
| hif | 12 | +10.59% |
| idolroad | 12 | -5.70% |

每个集合仅四个题族。20 族中有 9 族均值为正，10 族为负。分别删掉一个题族，在剩余 19 族等权时，点估计介于 -0.37% 和 +5.27%。这项诊断使用同一批开局，仅供判断结果对家族选择的敏感度。[题族数据](family-sensitivity.json)

| 同一台 LAN 工作站 | 原版 FanBudget | 开启罚项 |
|---|---:|---:|
| 整局选招进程 CPU 合计 | 1,326.74 秒 | 1,277.53 秒 |
| 每局选招 CPU | 22.11 秒 | 21.29 秒 |
| 非必选决策墙钟 P95 | 1.06 秒 | 0.91 秒 |

两方各有两个搜索线程和十秒决策限制，使用同一 Linux 引擎。60 局策略 CPU 的相对变化为 -3.71%。所有局都曾出现选招分歧，后续局面随之变化。两批并发调度分别使用八个和六个进程，部分时间重叠；同屏开发计时见 [开发一致性和计时](../fan/)。正式局均无软截止、硬超时或失败。

五集合各四题族、每族三个新种子。面板排除了全部 24 个拟合题族、首个罚项面板十个题族和此前两组重规划面板。以集合内题族、族内牌序分层重抽 20,000 次。Mac 上的原版 rules 67 引擎重放 120 局、3,584 个动作，所有终分一致。批次仅限练习。[抽样和协议](design.md) · [逐局分数](scores.csv) · [统计汇总](summary.json) · [裁判复核](stock-replay.json)

## English

On 60 fresh paired natural games in 20 families, adding the centered recycle price directly to FanBudget changed the family-weighted geometric terminal score by +2.75% (95% interval -9.24% to +15.57%). The process CPU change was -3.71%. All 120 games replayed on a separate stock rules-67 library.
