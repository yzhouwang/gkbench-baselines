# 同一公开局面中，哪张牌先到手值多少分

在模型拟合之外的题族里，预先按哈希为 Sense、Logic、Anomaly 各选一个还剩至少两回合的局面，并固定一对实体卡、当前动作及抽牌数。每个局面重复 64 次。从同一存档分叉，让 A 或 B 占据同一个即将抽到的卡槽，另一张延后，其余卡槽和当次游戏随机数两边完全相同。两边后续均由同一公开 UINet 2.1 看见新手牌后自行决策，直至终局。每个局面使用新的后续随机数，保留指定两张实体卡恰有一张马上抽到且重洗池相同的样本。

| 类型及回合 | A 先抽到 | B 先抽到 | A 平均终分 | B 平均终分 | 配对差 A−B，95% 区间 | 冻结模型预测 A−B |
|---|---|---|---:|---:|---:|---:|
| Sense　17/20 | 振る舞いの基本 | シュプレヒコール+ | 394,366 | 290,142 | +104,224 ［+75,003，+134,935］ | −3,516 |
| Logic　6/10 | 眠気 | 届いて！+ | 455,090 | 468,935 | −13,846 ［−25,994，−1,589］ | +489 |
| Anomaly　7/10 | 結果としての今+ | 巻き返し+ | 69,738 | 81,268 | −11,531 ［−16,303，−6,650］ | −255 |

三例中，模型在 Sense 和 Logic 两个局面预测反向，在 Anomaly 局面预测对方向，但估小了差距。模型按卡、强化和偶像类型给价，换算成原始分时再乘以当前局面的公开分数尺度。这三行能定位该模型遗漏的局面差异。总体方向命中率应看全部诊断题族。

Sense 例的下一次实际出牌解释了“抽到一张牌”和“打出这张牌”的差别。先抽「振る舞いの基本」的 64 条路线上，UINet 下一手 **0 次**打它，**40 次**打「魅惑のパフォーマンス」。先抽「シュプレヒコール+」时，下一手 **56 次**打「シュプレヒコール+」，**0 次**打「魅惑のパフォーマンス」。这说明换牌改变了后续出招；终分差还包含这些决策以后的所有效果。[独立重放的下一手公开动作](first-public-actions.json)

区间在各自固定的局面内按 64 对后续随机数重抽 20,000 次。它描述此公开局面、此重洗池、此公开续行中的条件效应。独立的洗牌前逆位置换实现重放了 384 条终局轨迹，复核了 2,847 个公开续行动作。 [预选局面](cases.json) · [逐副牌序的终分与决策](paired.json) · [独立核验](verification.json)

## English

For one preselected public checkpoint per idol type, we exchanged the timing of two physical cards and held the public continuation policy fixed. We repeated each pair on 64 fresh suffixes conditional on exactly one card being drawn immediately from the same recycle pool. The paired terminal contrasts above apply to the selected checkpoints and continuation. The frozen model predicted the wrong sign for Sense and Logic, and substantially underestimated the Anomaly contrast. Independent inverse-shuffle replay verified all 384 trajectories.
