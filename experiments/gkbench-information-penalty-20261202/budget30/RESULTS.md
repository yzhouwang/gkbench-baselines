# 用释放的 CPU 增加配对牌序 / CPU-calibrated 30-world search

首个面板上，16 世界罚项搜索花了 126.67 进程 CPU 秒，FanBudget 花了 230.51 秒。据此在读取第二面板成绩前固定为 30 世界。估算为 16 × 230.51 / 126.67 ≈ 29.12，取最近偶数。候选与原生转移数沿用冻结版本。真实程序及 20 族、60 副开局与第二面板逐字核对。

| 对照 | 完整对局 | 终局几何变化 | 95% 区间 | 胜 / 平 / 负 | 实际 CPU 差 |
|---|---:|---:|---:|---:|---:|
| on30/fan | 60 | -11.19% | -25.93% 至 +2.50% | 25 / 5 / 30 | -29.95% |
| on30/on | 60 | -2.96% | -19.99% 至 +15.83% | 27 / 6 / 27 | +53.94% |
| on30/off30 | 60 | -7.28% | -22.38% 至 +9.58% | 23 / 9 / 28 | -14.59% |
| off30/fan | 60 | -4.21% | -18.26% 至 +10.01% | 28 / 5 / 27 | -17.98% |
| off30/off | 60 | +9.30% | -7.39% 至 +29.92% | 31 / 11 / 18 | +76.14% |

on30/FanBudget 同牌序实际 CPU 分别为 686.75、980.33 秒。预设 ±5% 匹配窗判断为未达到。每个家族先平均其正分配对对数比，再平均家族并指数化。区间在集合内重抽家族，在家族内重抽牌序，共 20,000 次。

原规则 67 裁判独立重放 120 个新增完整对局、3,526 个动作，并逐步核对 30 个世界、10,000 次转移、对应罚项开关。新增运行失败 0 局。

[冻结方案](design.md) · [逐局原始对照](scores.csv) · [计算量和置信区间](summary.json) · [原核裁判回放](stock-replay-on30-off30.json)

## English

The prespecified 30-world challenger changed the family-weighted score by -11.19% versus the released FanBudget with -29.95% measured CPU change. The budget came only from timing the previous, disjoint 20-deal pilot. The evaluation uses 60 independent natural starts and the original rules-67 referee.
