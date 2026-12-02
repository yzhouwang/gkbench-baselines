# 校准回收抽牌罚项与原版 FanBudget

在 35 个已评过的题族中，改用两个全新的自然牌序，校准罚项对原版 FanBudget 的题族等权几何分数变化为 **+9.63%**，95% 配对区间为 **-5.47% 至 +35.51%**。70 对完整对局中 32 胜、6 平、32 负。每局算术均分差为 +24,741.4 分。

| 集合 | 题族 | 配对开局 | 终分几何比变化 |
|---|---:|---:|---:|
| 初 | 7 | 14 | +6.86% |
| 自建集合 | 7 | 14 | -11.29% |
| NIA | 7 | 14 | +21.67% |
| HIF | 7 | 14 | +47.86% |
| 偶像之路 | 7 | 14 | -7.15% |

35 个题族中，20 族终分几何均值提高、1 族持平、14 族降低。每族两副牌，集合分项只作描述。全部 70 个正分数配对进入几何比估计。

| 同一台工作站 | 原版 FanBudget | 校准罚项 |
|---|---:|---:|
| 整局选招 CPU 合计（秒） | 1,531.56 | 1,545.25 |
| 每局选招 CPU（秒） | 21.88 | 22.07 |
| 非必选决策 P95 墙钟（秒） | 1.08 | 1.09 |

CPU 相对变化为 +0.89%。两臂同时在同一工作站测试，每臂六个游戏进程，每局两个策略线程，每步十秒。两臂合计 0 次软截止，0 次硬超时。原版 rules 67 裁判重放了 140 局、4,178 个动作，0 局运行失败。[逐局分数](scores.csv) · [统计汇总](summary.json) · [裁判复核](stock-replay.json)

罚项倍率固定为 0.12203969855314946，来自与评测家族不相交的十个开发家族、960 局 UINet 固定公开策略。它使这些开发数据的题族归一化样本方差最小；实际决策翻盘能力由完整对局独立衡量。其他算子与牌权均继承现有 FanPriceOn。35 个题族覆盖五集合，每集合七个；本批种子在见到单位罚项的历史结果后封存。区间通过集合内抽题族、族内抽配对牌序的 20,000 次分层重抽获得。本实验测量已知题族的新开局。[冻结设计](design.md) · [面板](panel.json) · [尺度接线核查](gate.json)

事后检查中，影响最大的一副 HIF 牌序（AS-KZ38TFRV，seed 857793699）从 9,436 分增至 812,485 分，约 86.1 倍。保留家族中的另一局并维持五个集合等权，去掉这一个开局后的点估计为 +3.79%；去掉整个家族后为 +2.05%。70 个配对终分比的中位变化为 +0.00%。该局已通过独立裁判复盘并保留在主结果中。[敏感性分析](influence.json)

## English

On 70 paired fresh natural deals from 35 previously evaluated families, calibrated pricing changed FanBudget’s family-weighted geometric score by +9.63% (paired 95% interval -5.47% to +35.51%). Decision CPU changed by +0.89%. The coefficient was learned on 960 fixed-public-policy development games in ten separate families. The original rules-67 referee independently replayed 140 games.
