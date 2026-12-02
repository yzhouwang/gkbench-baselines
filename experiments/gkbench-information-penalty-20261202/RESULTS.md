# 重洗抽牌价值校正与 FanBudget

**建议继续使用原版 FanBudget。** 0.122 倍校准罚项在首批 70 对新牌序上高出 9.63%，在另外 25 个题族的 100 对新开局上低 0.64%，95% 区间为 −8.25% 至 +7.74%，同机实测 CPU 增加 1.16%。原系数与扩大模拟牌序的版本也没有达到事前约定的提分门槛。这些是本地练习成绩；当前公开基线仍为原版 FanBudget。

![重洗抽牌价值校正的配对终分和 CPU](comparison.png)

## 将罚项校准到 0.122 倍

系数只从固定 UINet 打法的 960 局开发数据估得。保留原版 FanBudget 的公开历史搜索、候选与算力分配，只将重洗抽牌的价值校正缩至原来的 0.122 倍。在此前测过的 35 个题族各发两次新牌，校准版比同机同牌序的 FanBudget 高 **9.63%**，95% 区间 **−5.47% 至 +35.51%**，32 胜、6 平、32 负，决策 CPU **+0.89%**。140 局、4,178 着全部通过原版裁判重放，零软截止和硬超时。[逐副成绩](calibrated/scores.csv) · [校准版报告](calibrated/RESULTS.md)

单个 HIF 开局对涨幅影响很大。题目 `AS-KZ38TFRV` 中，校准版得 812,485 分，原版得 9,436 分，分数比为 86.1 倍。保留这组回放作为主结果的一部分；事后去掉该局，其余开局的整体涨幅为 +3.79%。去掉整个题族且保持五个集合等权时，涨幅为 +2.05%。逐局分数比的中位数为 1.00。[题族与极端开局敏感性](calibrated/influence.json)

这一结果促成了另一次前瞻复验，算法和系数都被冻结。复验继续覆盖同样五个集合，每个集合另选五个题族，每题族四枚自然种子。最初的复验清单误用了另一个开发家族表，含有两个参与系数拟合的初题族。读取该批终分前纠正了清单，保留其他 23 题和 92 枚种子，在新清单下两臂全部重新运行。实际复验的 25 个题族与卡权训练的 24 族、系数校准的 10 族、首批测试的 35 族全部无重叠；两个替换题族用过开发局面做记账核验，这些局面没有用于拟合系数或选参。[复验设计](calibrated-confirm-v2/design.md) · [替换后的清单](calibrated-confirm-v2/panel.json)

独立复验结果为 **41 胜、18 平、41 负**。校准版每局平均消耗 29.00 个决策 CPU 秒，原版为 28.67 个。原版 rules 67 裁判验证了 200 局、5,885 着及全部终分，零超时、零失败。首批的 HIF 涨幅从 +47.86% 变为复验的 −3.14%，NIA 从 +21.67% 变为 −1.38%。各集合在复验中只有五个题族。两个面板描述性合计为 60 族、170 对、几何变化 +5.23%（−4.50% 至 +20.04%），73 胜、24 平、73 负。第二批在看到首批结果后才安排，独立复验的估计更适合用来决定是否替换当前基线。[独立结果](calibrated-confirm-v2/RESULTS.md) · [逐局分数](calibrated-confirm-v2/scores.csv) · [入组与回执哈希复核](calibrated-confirm-v2/scope-audit.json)

| 独立复验中的偶像类型 | 题族 / 对局 | 校准版相对原版 | 95% 区间 |
|---|---:|---:|---:|
| Sense | 4 / 16 | +4.66% | −10.67% 至 +20.93% |
| Logic | 9 / 36 | −2.13% | −16.27% 至 +14.61% |
| Anomaly | 12 / 48 | −1.23% | −9.60% 至 +8.18% |

各类型包含的集合与题数不同，分项用于描述表现。现有证据也不足以支持对某一种类型单独启用罚项。[按类型与题族汇总](calibration-summary.json)

实现中独立重放了 45 条在前缀已经计价、随后更换公共动作并重新搜索的开发路线。以未缩放费率复算整条路线，再乘 0.1220397，原生校准分与独立复算的最大绝对误差为 0 分。[校准前后的根值核查](calibrated/gate.json) · [前缀和重搜路线记账](calibrated/prefix-audit.json)

## 原系数直接接入 FanBudget

| 比较 | 题族 / 配对开局 | 终局几何分数变化 | 95% 区间 | 胜 / 平 / 负 | 实测决策 CPU 变化 |
|---|---:|---:|---:|---:|---:|
| 原系数，第一批 | 20 / 60 | +2.75% | −9.24% 至 +15.57% | 28 / 5 / 27 | −3.71% |
| 同一策略，追加的新题族 | 15 / 45 | −5.77% | −13.82% 至 +2.60% | 19 / 1 / 25 | +5.29% |
| 两批合计 | 35 / 105 | −0.99% | −8.90% 至 +7.74% | 47 / 6 / 52 | +0.09% |

两批结果的方向相反。第一批只要去掉表现最好的一个 NIA 题族，+2.75% 就降为 −0.37%。在追加面板中，15 个新题族里有 4 个改善、11 个下降。35 个题族合看是 13 个改善、1 个持平、21 个下降。两组使用同一台 LAN 工作站，累计决策 CPU 分别是加罚版 2,300.17 秒、原版 2,298.03 秒。正分配对的题族等权几何差为负，但以原始分数单位计算的每局算术分差为 +22,783 分。不同题族的终分量级差异很大。[60 对成绩](fanbench/RESULTS.md) · [45 对成绩](fanreplica/RESULTS.md) · [合并统计](fanreplica/descriptive-union.json)

看到首批成绩后才决定追加验证，追加试验开始前已冻结算法、全新题族与种子。两批合计是描述性统计。五个集合包括初、NIA、HIF、偶像之路和个人集合，涵盖 Sense、Logic、Anomaly。每个集合等量选题，每题族先取同牌序配对终分的平均对数比，再给每个题族相同权重。区间在集合内抽题族、在题族内抽成对开局，共重抽 20,000 次。全部 210 局、6,405 着通过原版 rules 67 裁判逐步回放，均无软截止或硬超时。[冻结设计](fanbench/design.md) · [追加设计](fanreplica/design.md) · [独立重算](fanbench/independent-audit.json)

## 把省下的算力用于更多模拟牌序

这里改用 UINet 提名两个根动作，再由 GNRPA 分别估值的简化版本。两种牌序预算都在同一台 Mac、同一批 60 个自然开局上与原版 FanBudget 比较。开罚策略中每个候选和每个模拟牌序的原生搜索预算固定为 10,000 次转移。

| 对照 | 终局几何分数变化 | 95% 区间 | 实测决策 CPU 变化 |
|---|---:|---:|---:|
| 16 个模拟牌序，开罚 / 原版 FanBudget | −8.48% | −26.64% 至 +7.15% | −54.49% |
| 30 个模拟牌序，开罚 / 原版 FanBudget | −11.19% | −25.93% 至 +2.50% | −29.95% |
| 30 牌序开罚 / 16 牌序开罚 | −2.96% | −19.99% 至 +15.83% | +53.94% |
| 30 牌序开罚 / 30 牌序关罚 | −7.28% | −22.38% 至 +9.58% | −14.59% |

30 个世界的预算只由前一批 20 局的 CPU 比例确定。独立 60 局上，实际 CPU 仍比原版低 29.95%，超出事先约定的 ±5% 匹配范围。给简化版更多模拟牌序付出了额外成本，本次仍由 FanBudget 得分领先。30 牌序关罚版发生四次软截止，均返回了已登记的动作，所有版本均无硬超时。16 牌序的两个试验分别包含 20 和 60 个开局，合计相对 FanBudget 为 −6.85%，相对自身关罚为 +4.13%，两项区间均跨零。Mac 与 LAN 在共同的 60 局上复现了原版全部 1,779 个实际动作和相同终分。[20 对初试](bench/RESULTS.md) · [60 对复验](replication/RESULTS.md) · [30 牌序四组对照](budget30/RESULTS.md) · [跨机核验与汇总](combined.json)

原定一小时窗口到香港时间 18:50。原系数直接加入 FanBudget 的 105 对及 30 牌序开罚的 60 局均在窗口内落盘。Mac 的两个补充批次写齐到 19:12，超过原定时间；其中 30 牌序关罚有 18 局、首次分歧复验有 10 个配对回执晚于 18:50。上述两项补充统计使用全部样本。校准版是收到继续指示后另起的一批。

## 罚项改变了什么

只对弃牌堆整堆重洗后立即抽取、且只取了其中一部分的第一批牌计价。对每条模拟路线，扣除抽中牌的估值总和超出该库存平均抽取价值的部分；若抽得较差，则把差额加回。GNRPA 在发现路线、选优和继续搜索时都用校正分数。真实对局始终由原版裁判计算终分。在独立开发局面，150 条候选中有 90 条在开启罚项后改变了内部胜出路线。[实现与路线重放](native/README.md)

在首轮 20 个同一公共局面的首次分歧中，分别强制双方首选、随后均交给原版 FanBudget，在原发牌上开罚方领先 15.48%。同一局面各另抽四个条件后缀，变为 +2.82%。再用 20 个独立题族的 60 个自然开局重复相同诊断，得到 −4.61%（95% 区间 −17.66% 至 +10.62%）。其中六个首选分歧只涉及同一饮料的不同槽位，把六项都计为零，整体仍为 −3.87%。首轮的首选优势没有在复验中重现。[首轮固定续行](first-change/RESULTS.md) · [独立自然牌序复验](first-change-rep/RESULTS.md) · [动作身份核验](semantic-audit.json)

卡牌权重由强制打出某卡后的公共续行终分估得。一张卡抽进手后是否有机会打出、与哪些新手牌配合，仍取决于后续局面。这一差别可以量化。在 960 局固定 UINet 打法上，原罚项使同题终分方差增加 27.66%（95% 区间 +4.56% 至 +58.04%）；这是固定打法的诊断。另有 960 局随机公开打法用于对照。两种打法平均有符号罚项的区间都覆盖零。[权重拟合与 1,920 局校验](value/RESULTS.md) · [解释力与校准](value/predictiveness.md)

## English

Keep the released FanBudget policy. Charging the full estimated value of unusually lucky recycle draws changed the family-weighted geometric score by −0.99% over 105 paired deals at +0.09% measured decision CPU. Calibrating the coefficient to 0.12204 on 960 independent public-policy development games produced a +9.63% estimate on 70 fresh deals from 35 previously tested families. One HIF game contributed a score ratio of 86 to 1.

With the coefficient fixed, 100 new paired games from 25 separate families gave **−0.64%** (95% interval −8.25% to +7.74%), with 41 wins, 18 ties and 41 losses and +1.16% decision CPU. Both arms completed all 100 games with zero timeouts. The original referee reproduced all 5,885 moves. The family list was corrected before inspecting scores when two development families were found on its first version. All games were rerun under the corrected manifest. A simpler 16-world policy used 54.49% less CPU than FanBudget on a separate fresh panel, with a score estimate of −8.48%. Increasing the budget to 30 worlds gave −11.19% versus FanBudget with 29.95% less CPU. These practice results have not been submitted.
