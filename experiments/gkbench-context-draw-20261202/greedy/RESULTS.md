# 冻结公开 UINet 2.1 单步出牌与 FanBudget 的自然对局

同样的五个集合、31 个题族、186 副新牌序，直接执行 UINet 最高概率合法动作的终分相对发布版 FanBudget 为 **-15.79%**，95% 区间 **-24.32% 至 -6.50%**，UINet 取得 67 胜、2 平、117 负。反向以 UINet 为基准，加入完整 FanBudget 搜索后终分变化 **+18.76%**，区间 +6.95% 至 +32.14%。每个集合等权，集合内每个题族等权，再按自然牌序中的配对正分比聚合。

| 集合 | 题族 | 完整配对 | UINet 相对 FanBudget 的终局几何分变化 | 95% 区间 |
|---|---:|---:|---:|---:|
| 初 | 3 | 18 | -14.19% | -38.93% 至 +18.77% |
| HIF | 7 | 42 | +0.24% | -13.72% 至 +16.18% |
| NIA | 7 | 42 | -6.15% | -17.02% 至 +6.79% |
| 偶像之路 | 7 | 42 | -39.66% | -57.20% 至 -15.89% |
| 个人集合 | 7 | 42 | -13.09% | -24.00% 至 -2.53% |

在 186 对中两方终分均为正。检验使用与主实验相同的分层配对 20,000 次自助抽样。单步网络每步仅获得公开手牌、状态、局面及合法动作表，按原顺序取概率最高者，任意平局取第一可选动作。使用与抽牌价差标签相同的 UINet 2.1 权重、单线程推理和公开编码。它每步重新看公开局面。FanBudget 同时改变候选选择和中后续搜索，并投入更多计算，因此这项比较显示完整搜索对网络贪心打法的综合作用；它不能单独估计更换网络后的增益。

直接网络在 Mac 上运行，共计 **150.47 个进程 CPU 秒**，平均每局 **0.809 秒**。包含公开屏幕提取、编码、非强制步的 ONNX 推理和动作选择，共 5,184 步，其中 5,145 步有多于一个选项。每个非强制步 CPU 耗时的中位数、95 分位和最大值分别为 27.87 / 44.38 / 71.65 毫秒。另有两个工作进程共用各自一次冷启动，分别花费 0.795 / 0.798 个 CPU 秒。FanBudget 在另一台工作站运行，按各自主机报告算力。

原版 rules 67 裁判从相同种子重放全部单步网络局，每一步还单独重新计算公开 UINet 的动作并匹配。FanBudget 成绩来自同一面板的原版裁判独立验证记录。[逐局成绩和 CPU](scores.csv) · [UINet 独立核验](verified.json) · [FanBudget 独立核验](../bench/verified-fan.json) · [汇总与各偶像类型](summary.json)

## English

Greedy public UINet 2.1, given the identical 186 natural deals, achieved -15.79% relative to FanBudget in collection-balanced geometric score (95% interval -24.32% to -6.50%). FanBudget relative to greedy UINet achieved +18.76%. This measures the end-to-end added value of the complete search policy. Both the algorithm and its compute change. The direct network took 0.809 decision process CPU seconds per game on the Mac. All 5,184 actions and terminal rewards reproduced under the independently loaded stock referee.
