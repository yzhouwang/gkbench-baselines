# 在完整 FanBudget 中检验重洗罚项 / Recycle pricing inside FanBudget

`FanPriceOn` 和 `FanPriceOff` 保留发布版 FanBudget 的 UINet 候选、共前缀反序世界、预算余额、早停、高熵收缩和公开历史协调规则。每个原生 GNRPA 仍有 10,000 次逻辑转移预算。实验版在生成路线、比较公共分歧的修复路线以及向根回传时使用已冻结的抽牌罚项。冻结模型的缩放系数只读该次真实决策的公开局面。[实现](fan_price.py) · [原生权重和评分接口](../native/README.md)

协调时，每个世界分别保存已走前缀的累计费用、原始终分和整条路线的累计费用。执行一招新公共动作后，仍沿用旧提案的世界保留旧整条路线的估值。需要修复的世界只把已走前缀的费用加入新搜索的后缀。引擎拒绝原生路线时，使用发布版的同一贪心后备并按实际出牌累计费用。算术回传可以保留负的校正值。高熵分支进入 `log1p` 时，对负值使用零并记录个数。

在 10 个归档局面比较了关罚版、同一研究库运行的原版 FanBudget、原发布加速库运行的原版 FanBudget。关罚与两个对照的选招、全部根估值、预算余额、块数、原生搜索次数和其余发布指标逐项相等。覆盖低熵早停、常规和高熵扩容三个分支。启用罚项在这 10 个开发局面改变了两次真实首选，368 个根动作／世界回报均为非负，22 次拒绝搜索进入原版贪心后备。[开发门槛](gate.json) · [开发原始结果](parity.json) · [发布库独立结果](release-reference.json)

另从未经干预的模拟根完整重放 1,133 条校正候选，覆盖根动作、协调中保持旧后缀、另选动作后重新搜索等情况。原始终分、累计价差、有效发牌次数和校正终分均可逐步重建。[重放脚本](parity.py)

在同一台机器上将原发布库与实验库分别常驻一个预热进程，按相反次序重复十个开发局面，每种算法 20 次决策。原发布 FanBudget 使用 34.39 个进程 CPU 秒，开罚实验版使用 34.87 秒，增加 1.40%。两种算法均保持单次 GNRPA 10,000 转移。同一实验库中的另一组对照测得开／关罚为 30.12／30.16 秒。计时不含开发路线重放。[真实双库计时](binary-timing.json) · [同库计时](cost.json)

## English

The direct ablation meters every surviving public prefix and native continuation while retaining FanBudget's outer implementation and sampled worlds. The price-off action and all published metadata matched the separate released memoized kernel on ten archived development screens. The corrected search was verified by replaying 1,133 complete candidate paths. The short development parity panel provides implementation evidence; held-out game scores are recorded separately by the evaluation runner.
