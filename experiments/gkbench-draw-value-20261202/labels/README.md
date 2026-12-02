# 同一局面换一张抽牌的终分差

共记录 **6,531 对**换牌干预，来自 35 个题族的 1,400 个自然开局。按题族先切分，27 个拟合题族贡献 5,027 对，8 个开发验证题族贡献 1,504 对。4,822 对的终分随所抽实体变化。成对终分绝对差的中位数为行动前公共估分尺度的 4.00%，均值为 22.68%。每对保留两个原始终分。306 种卡牌编号与强化等级组合在换牌对比中出现。

| 偶像类型 | 配对换牌数 |
|---|---:|
| Sense | 2,144 |
| Logic | 1,876 |
| Anomaly | 2,511 |

全部 6,531 个交换后的原生状态均经独立逆向构造逐字节复现。未改动的 rules 67 裁判重放 1,400 条自然路线的 45,936 步，以及全部 B 路线换牌后的 84,255 步，全部终分一致。164 个无交换双胞胎状态完全相同。按每族第一局复算 3,288 次公开 UINet 动作，全部与记录一致。[核验汇总](audit.json) · [原版公开输入](screens.jsonl.gz)


在 rules 67 的自然开局中，UINet 2.1 先依照公开画面选招。同一状态的两份模拟器随后执行这一招。普通弃牌堆重洗且当次只需抽其中一部分时，保留 A 的自然发牌。在 B 中，从当次将抽到的 k 张中均匀选一个位置，再从余下 n−k 张中均匀选一个位置，交换两个实体。其余实体的位置及交换时的游戏随机数状态全部相同。选择交换位置的外部随机源只依赖题号、开局种子与行动序号，未使用牌的身份或收益。

一行标签的 card_a 是 A 当下取得的牌，card_b 是 B 在同一位置取得的牌。两边均运行确定性的公开 UINet 到终局。随后手牌不同，两边可以作出不同选择。原始标签为 score_a − score_b，换算为公共分数尺度时除以行动前的 root_scale。两条路线的区别包括提早取得某张牌，以及让另一张牌稍后才出现。实际规则中的抽入手触发、强化与后续组合均保留。

每次公开行动只干预该步首个合格的普通重洗批次。整堆全抽、普通有序牌堆与 Synchro 的独立取牌流程不触发。收录所有出现的合格批次，包括同名同强化、两边同分的样本，以及配对后续是否会再次重洗的不同结果。自然轨迹按已冻结的 1,400 副开局决定；每个合格画面只抽一组换牌位置。极为相近的局面或同一局的多行标签有相关性，整个数据按配置题族先切分。二者是在同一台确定性引擎中执行的受控换牌干预；具体后续中，卡牌效果可改变游戏随机数的消耗次序。

**核验。** 原生采样钩子只在指定模拟器、完成原版洗牌后、发出该批之前交换两个物理槽。先逐项核对 A/B 相同的交换前物理排列和 RNG，再检查最终排列恰好只换两处。第二份独立实现复制原版 Fisher–Yates 的位置映射，在原版洗牌开始前先交换对应的两个来源位置，让未改的洗牌代码完成顺序变换；这条途径逐字节比较替换后的整份原生局面。原版 rules 67 裁判从种子重放所有自然轨迹，又从干预后状态重放所有 B 续行及终分。每个题族的第一个自然开局另做同动作无干预的双胞胎核验，并用原版引擎与公共网络复算实际动作。

另试了一种更早的换位时点，即在玩家执行整招之前就调换两张弃牌的位置。当两张牌原本都在弃牌中时，这个额外核查经常能得到相同局面；因为两张牌在动作与实际重洗之间可能受其他效果影响，其逐字节等价性应由记录决定。标签和正式复核均使用上述精确的洗牌边界。

另按预先定下的元数据顺序，为三种类型各选了一个训练题族的第一个自然开局，固定最早满足至少四种候选抽牌的公开画面。将该批第一个位置与每个未抽到的实体逐一互换，所有持牌方案都用公共 UINet 打到终局。初 Anomaly 题 AS-HSAEP7SF 的第 5 回合，第一张换为「演出計画+」得到 338,967 分，换为「リスキーチャンス+」得到 4,377,630 分。Sense 的对应例子范围为 73,919 至 96,536，Logic 为 483,334 至 709,533。每个例子只固定一副自然后缀，只用于展示训练标签的含义。 [固定画面的全部局末得分](fixed-screens.json)

[冻结家族、分区和种子](manifest.json) · [训练数据](pairs.jsonl) · [数量和校验和](summary.json) · [原始配对和可重放快照目录](games/) · [标签生成](generate.py) · [原裁判重放](verify.py) · [反向构造](inverse.py)

## English

The dataset contains 6,531 paired interventions on 1,400 natural openings in 35 families (5,027 fit labels and 1,504 development labels). Stock replay verified every natural score and all 6,531 alternate continuations. An inverse shuffle intervention produced bit-identical native successor states for every pair.

For each eligible natural public-policy decision, clone the simulator before executing the chosen public move. At the first immediate partial draw after an ordinary graveyard recycle, arm A keeps the natural shuffle. Arm B exchanges one uniformly chosen physical slot in the draw batch with one uniformly chosen slot in its remainder. Every other slot and the game RNG at the exchange are shared. This is a controlled draw-availability contrast on a fixed natural checkpoint, with the same greedy public UINet used in both continuations. The card displaced from the batch remains available later. Rows from the same natural game can share the same natural terminal score; the family split is frozen before scoring. The original referee replays the natural arm and the post-intervention continuation, and an independent implementation constructs the alternate permutation before the unmodified shuffler to verify the boundary state.
