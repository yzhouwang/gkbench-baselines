# 公开条件组合 / Public conditional options

在线策略在同一公开状态比较三种完整控制器。第一种采用当前公共策略，作为保留方案。第二种固定公共策略提名的首步，并在另外三个抽样世界中用 GNRPA 寻找后续路线。第三种固定 GNRPA 投票提名的另一个合法首步，投票相同按公共策略排序。没有原生投票时仍由公共排序提名备选。如果 GNRPA 自由选择的首步不符，就强制候选首步，再搜索该世界的一条续行。每次原生搜索上限 2,500 次转移。原生搜索提出路线，每份方案都由公开策略实际执行到终局后才获得验证分。

每份方案提取最多两个后续公开决策。后续规则用已执行的公共动作意图、相对回合、当前可见手牌与示例手牌的重合程度选择动作。打牌意图按卡牌 ID、升级、自定义和成长效果匹配，饮料按饮料 ID 匹配。当前合法菜单将意图重新映射到槽位。重复且公开规格相同的牌选择首个合法槽位。遇到未覆盖的状态即转回固定公共策略。完全相同的控制器用于各个验证世界。多重集重叠规则对状态效果的区分有限，未来扩展可以针对真正改善终局的分支再评测。

候选先在提名世界拟合并冻结，随后另取两个独立命名空间生成的验证牌序，每个候选在这两个相同的牌序上完整打完，比较终局 log1p 得分和。胜者执行首步，剩余两次决策保留同一方案，中间不给未预见牌序单独再求原生路线。三个动作以后重新规划，因此该轮验证的后备策略与更远的实际重新规划存在差别。截止前未完成全套比较时保留公共策略。估计只使用两副验证牌，样本波动大。原始 SDK 抽样会重新洗牌；未在该规划器内重建来自历史置顶或部分插牌的条件分布。
 
## 验证与速度

- 在精确小题中，直接拿分得 6，准备后照原后备动作只得 1。冻结的公开条件动作在红、蓝两种不同的新手牌中均得 10。两种新手牌均包含额外干扰牌，核心卡的位置与提名时相反。遇到第三种无覆盖手牌时回退得 1。另测了升级不符及回合已过的失配情况。[精确反例与回归测试](test_conditional.py)
- 九次真实引擎步进逐步核对界面，相同试验动作前后的完整界面与 SDK 裁判逐项一致，包括本回合已打的牌。早期长局面若用 4 副验证牌，三次决策耗时分别为 9.61、9.83、9.57 秒，其中一次提前退回原策略。正式选用两个验证牌序，在看测试成绩前冻结。[开发记录](development-profile.json)
- 两个开发局面上分别测试同一候选、相同牌序的批量和逐局 ONNX 推理。原策略 12 条终局得分全部一致，耗时合计批量 8.17 秒、逐局 8.25 秒。新策略 12 条同样一致，对应 7.71 和 7.70 秒。计时包含模拟和编码，单场多样性和批大小都会影响结果。正式运行采用跨候选精确缓存公共动作、逐个推理。[基准脚本](profile_batch.py)
- 准备与兑现另有四组配对实验。五个训练外家族各八副牌，逐项比较了固定准备或打分首步后，GNRPA 条件规则能否提升可实现的终局分数。固定相同局面、牌序与条件规则后再换入新公共策略，可检验训练是否改善准备后的续行。[准备与兑现结果](setup/RESULTS.md) · [学得的后备策略](setup/LEARNED-TAIL.md)

## English

The planner mines two observable follow-up decisions from three GNRPA proposal worlds. A controller resolves legal actions by public card semantics, carries its public history for two decisions, and reverts to a fixed public policy on unsupported observations. Each controller is frozen before two additional paired worlds are drawn for terminal scoring. Scoring uses only the observable policy at play time. The comparison budget was fixed after timing development positions. The published FanBudget remains an independent baseline.
