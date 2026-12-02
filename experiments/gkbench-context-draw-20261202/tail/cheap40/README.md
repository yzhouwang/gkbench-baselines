# 固定八个公开局面的低成本续行样本

本目录为八个既有公开局面各增加 40 个独立 RNG 后缀，仍要求同一重洗池、相同抽牌张数且两张指定实体恰有一张立即入手。用域 `eight-family-cheap-greedy-control-variate-rules67-v1` 的哈希从小到大按尝试编号处理，排除以往记录的后缀 RNG 和既有研究的开局种子，共 1,874 个已用数值。每个局面取首 40 次符合条件的结果。资格只使用换牌前后的物理位置、卡牌身份、重洗池和池内抽牌张数。

每个后缀的两个分支均由贪心公开 UINet 2.1 运行至终局。CSV 的 `uinet_a` 与 `uinet_b` 分别为先抽指定的 A 或 B 的终分，`uinet_difference` 为 A−B。CPU 列为该分支所有公开选招调用的进程时间之和，含取得当前公开画面，加载和裁判推进另外执行。每条分支独立核对 stock 引擎的合法动作和实际终分。换牌后的状态还由洗牌前逆向换位方式逐字节复现。

[320 对原始终分](scores.csv) · [原核重放数量、分局面均值与 CPU](summary.json) · [实体换牌逆向核验](inverse.json) · [预选随机数与输入校验和](manifest.json) · [固定八个局面](../extension/cases.json)

## English

Forty new conditional suffixes per frozen family screen were generated under a distinct RNG domain. Each pair preserves the exact same forced action and physical card identities as the costlier FanBudget crossover. Greedy public UINet plays both branches to terminal. Score differences are A minus B; post-draw states and terminal trajectories were independently checked.
