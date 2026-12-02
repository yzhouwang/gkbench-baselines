# 信息罚项的独立整局复制 / Independent full-game replication

在打开首轮统计前封存 20 个不同家族、60 副自然新牌序和全部算法参数。五个集合各四族、每族三副。每个家族与第一面板及本次拟合数据互斥。三种算法各自在 Mac 上从头打到终局。原版 FanBudget 的逐局真实选招成本也在同一台机器重新测量。

| 比较 | 完整对局 | 等家族权重几何差 | 95% 区间 | 胜 / 平 / 负 | 实际 CPU 差 |
|---|---:|---:|---:|---:|---:|
| on/off | 60 | +2.76% | -18.21% 至 +24.44% | 30 / 3 / 27 | -2.28% |
| on/fan | 60 | -8.48% | -26.64% 至 +7.15% | 25 / 4 / 31 | -54.49% |
| off/fan | 60 | -10.94% | -22.51% 至 +0.34% | 21 / 4 / 35 | -53.43% |

on 为开启罚项、off 为关闭罚项，两个方案每个候选世界均用 10,000 原生转移。fan 是正式发布的 FanBudget。区间按集合内题族、题族内配对牌序分层自助重抽 20,000 次；题族等权。

| 策略 | 完整局数 | 实际选招 CPU 秒 | 非必走决策 p50 / p95 / max 秒 | 软 / 硬超时 |
|---|---:|---:|---:|---:|
| on | 60 | 446.11 | 0.122 / 0.473 / 0.932 | 0 / 0 |
| off | 60 | 456.52 | 0.121 / 0.504 / 1.137 | 0 / 0 |
| fan | 60 | 980.33 | 0.273 / 1.034 / 2.374 | 0 / 0 |

原版 rules 67 裁判复核 180 局、5,308 着，正式运行失败的有 0 局。两组开关在 60 副牌序中改变过出牌。开罚的 1752 个可选决策中有 1604 次出现非零目标修正；原生搜索拒绝 41 次，关罚为 53 次。成对比较的 CPU 字段和分母见数据。

[封存设计](design.md) · [自然开局清单](../fanbench/panel.json) · [逐局成绩](scores.csv) · [分组、计算和区间](summary.json) · [独立原版回放](stock-replay.json)

## English

The replication used 60 fresh deals in 20 separate families that did not participate in the initial pilot or fitting. On/off changed the paired geometric score by +2.76%; the release comparison on/FanBudget was -8.48%. The two groups were preregistered before the first pilot scores were opened. Original referee replay results, runtime and failures are reported above.
