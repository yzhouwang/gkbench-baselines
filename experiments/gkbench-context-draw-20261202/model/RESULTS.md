# 公开局面抽牌估值

在 8 个题族、1,504 次留出换牌上，新模型预测哪一张先抽更好的命中率为 **57.42%**，上一版静态模型为 **57.60%**。对 1,059 对有实际分差的记录计算命中率，每个题族等权，预测平局计半次。新模型的 95% 区间为 53.19% 至 61.61%，配对命中率差为 −0.17 个百分点，95% 区间为 −3.16 至 +3.30 个百分点。

| 留出指标 | 预测两牌等值 | 静态卡价 | 局面卡价 |
|---|---:|---:|---:|
| 题族等权、相对于零价差的均方误差 | 1.00000 | 0.99683 | 0.99384 |
| 预测胜负方向 | 50.00% | 57.60% | 57.42% |

新模型的均方误差较零预测改善 0.616%（95% 区间 −0.033% 至 +1.232%），较静态模型的误差降低量相当于零预测误差的 0.298%（−0.147% 至 +0.702%）。20,000 次配对自助法先抽题族，再抽同题族的自然开局，并保留同局的全部交换。全量留出预测逐点经部署接口复算，最大的绝对数值差为 2.1×10⁻¹⁷。[拟合与区间](training.json) · [部署预测、三种类型分项与方向区间](inspections.json)

为检验拟合头实际利用了多少局面信息，在同一题族内打乱回合、手牌、增益等完整公开画面的配对，保留原来的卡对和标签。2,000 次重新配对的平均均方误差为 0.99402，正确画面为 0.99384，只有 **0.018 个零预测误差百分点**的差异。38.45% 的打乱结果误差低于原配对。这个事后核查描述固定模型对画面的敏感性。替换后的卡对与手牌可能出现自然数据中很罕见的组合。[画面置换检查](shuffle-context.json)

## 三个固定局面的价差

每行固定抽牌前局面、已选动作及后续公开 UINet 2.1。真实值为同一对卡在同一重洗池、64 副独立后缀中的 A 先抽减 B 先抽的平均终分。三个局面均来自诊断题族，之前已经看过它们的结果，仍全部排除于本次拟合和正则选择。

| 类型与回合 | A / B | 实测平均终分差 | 静态预测 | 局面预测 |
|---|---|---:|---:|---:|
| Sense 17/20 | 振る舞いの基本 / シュプレヒコール+ | +104,224 | −3,516 | −15,685 |
| Logic 6/10 | 眠気 / 届いて！+ | −13,846 | +489 | +1,092 |
| Anomaly 7/10 | 結果としての今+ / 巻き返し+ | −11,531 | −255 | −669 |

在已充分重复的这三个例子中，局面版仍有两个方向错误，Anomaly 的预测幅度远小于实测。UINet 在这些比较中始终固定，并产生了可重复的较大收益差。拟合器对同一打法人群中已存在的差异也有明显误差，不能把这部分误差归咎于 UINet 的能力上限。原始反复干预与逐步验算见研究工作区 `gkbench-draw-value-20261202/examples/RESULTS.md`

## 部署与训练

在前一版 27 个拟合族的 5,027 个普通重洗交换上，将卡牌印刷效果与 22 个公开变量联合拟合。变量包括手中行动牌、心理牌和偶像牌的比例、手中张数、剩余回合、体力、公开增益和当前姿态，还加入候选牌是否与手中同 ID 的牌重复一项。牌组间共享印刷效果，保留上一版的静态卡号收缩与类型项。每个真实决策根节点固定一份牌价，整次 GNRPA 搜索的假想世界共用。状态摘要没有显式编码手中每一对具体技能的组合，部署时从当前公开根局面外推到下游模拟重洗。

五折按题族交叉验证只在 27 个拟合族内进行，动态项岭系数从 3、30、300 中选定 30。三种强度的相对零预测交叉验证误差为 1.01131、0.99563、0.99652。冻结模型覆盖 1,829 个卡牌及强化等级组合。输入价表全置零时，三个牌型各选的一个固定局面出招与全部官方搜索元数据相符。开启局面价表后，142 条有非零价格的原生搜索路线均经独立重放。三个局面的完整公开查表运算平均用 0.019–0.029 个进程 CPU 毫秒。完整对局成本另行实测。[冻结模型](context-model.json.gz) · [原生核验](gate.json) · [独立重建](rebuild.json) · [事先冻结的方案](design.md)

## English

A context-sensitive recycle valuation jointly fits static card effects and interactions with public hand composition, remaining turns, stamina, buffs, stance and duplicate card identity. On 1,504 swaps in eight held-out families the new model reduced family-normalized squared error to 0.99384 versus 0.99683 for the static model. The confidence interval for the incremental reduction contains zero. Direction accuracy on 1,059 nonzero score contrasts was 57.42% versus 57.60%. The two models predicted the wrong direction on the same two repeatedly tested checkpoints. Matching the correct checkpoint to its card pair only narrowly improved error over permuting public checkpoints within the same family. The deployable implementation reproduced all held-out predictions and passed 142 priced native search replays.
