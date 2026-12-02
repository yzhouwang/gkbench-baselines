# 同一抽牌分支，更换后续玩家

在上一轮封存的 Sense、Logic、Anomaly 三个公开局面中，各重新生成 8 副满足同一重洗条件的独立后缀。中途从实际发牌的 A 或 B 分支分别让 UINet 与原版 FanBudget 打到终局。UINet 可以根据新牌调整动作。FanBudget 同样只能看公开局面，拥有搜索预算。一个配对包含四条真实终局路线。

| 局面 | UINet 的平均 A−B 原始分 | FanBudget 的平均 A−B 原始分 | 更换续行后的差值变化，95% 区间 | FanBudget 相对 UINet 的几何终分变化 |
|---|---:|---:|---:|---:|
| AS-R7RWQNQ4 PLAN1 | +101,606 | +35,804 | -65,802 ［-127,944 至 -990］ | +19.25% |
| AS-Q7C672CX PLAN2 | -20,124 | +9,031 | +29,155 ［-25,471 至 +82,522］ | -0.28% |
| AS-HXJN46AG PLAN3 | -14,659 | -15,909 | -1,250 ［-13,718 至 +11,067］ | +22.69% |

Sense 局面上，同样两张牌的公开续行分差缩小约 6.58 万分。其差值变化在 8 对样本的百分位自助区间下刚好低于零。以对称零分布为假设、枚举所有符号的双侧检验得到 p=0.125。Logic 的点估计方向翻转，其区间较宽。Anomaly 的分差在两种控制器下接近。上述三个局面展示控制器依赖性，外推能力需要另测。

原版 rules 67 重放 96 条续行，所有合法动作、公开观测和终分一致。独立逆置换构造逐字节复原 48 个换牌后状态。为每条 FanBudget 续行额外用一份反转的隐藏牌序和改写的游戏 RNG 检查 SDK。发布版按同一公开画面规范化其采样世界后，两份搜索起始状态逐字节一致。公开控制器在新牌到手后从零预算银行接手。

| 后续玩家 | 总决策数 | 决策 CPU 秒 | 非强制选择墙钟 p50 / p95 / max（秒） | 软截止 / 硬超时 |
|---|---:|---:|---:|---:|
| uinet | 358 | 6.74 | 0.019 / 0.023 / 0.039 | 0 / 0 |
| fan | 345 | 168.81 | 0.263 / 0.881 / 1.509 | 0 / 0 |

决策 CPU 不含模型加载与裁判推进。UINet 的调用包括重新取得公开观察和一次单线程概率预测，FanBudget 的子进程时间包括其最高两线程的搜牌过程。上表的耗时是各控制器使用自身配置的成本。每屏自助区间重抽同一 RNG 的成对四个分支；家族面板的总区间重抽家族及其中后缀。各屏从同一自然开局的完整存档起步，单独重采未来 RNG，只接受固定重洗池中 A、B 恰有其一马上入手的后缀。这个分布适用于控制实验，未测量所有自然前缀在给定公开界面下的发生权重。

[协议](design.md) · [封存的后缀与哈希](manifest.json) · [四路逐局原始分](scores.csv) · [原核回放](stock-replay.json) · [分项统计](summary.json)

## English

On 24 matched suffixes across three frozen demonstration screens, replacing greedy UINet with the released public FanBudget planner changed the mean draw contrast by −65,802, +29,155 and −1,250 raw points for Sense, Logic and Anomaly respectively. Each comparison uses identical branch checkpoints. The three cases have different score scales and cannot establish the frequency of such changes.
