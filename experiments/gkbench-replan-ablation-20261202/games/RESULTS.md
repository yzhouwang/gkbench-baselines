# 在 FanBudget 自主打出准备牌后重规划一次 / One natural replan in a full game

**保留 FanBudget。** 在原协议能够完成的 19 个新牌序上，加入 GNRPA 提案的方案领先 1.21%，95% 区间为 −6.93% 至 +8.66%，整局选招 CPU 多花 6.67%。另一个牌序触发原生模拟器错误。五个集合各两套牌组，十个家族均有可验证成绩。

| 原协议，19 个配对牌序 | 等家族权重几何差 | 95% 区间 | 胜／平／负 | 算术均分差 |
|---|---:|---:|---:|---:|
| 带 GNRPA 提案重规划 B / FanBudget F | +1.21% | −6.93% 至 +8.66% | 3／14／2 | +1,535 |
| 神经双选重规划 C / FanBudget F | +0.13% | −6.41% 至 +6.99% | 3／14／2 | −11,346 |
| B / C | +1.08% | −1.72% 至 +3.77% | 2／14／3 | +12,881 |

13/19 局自然触发干预。两种重规划每次均完成四个选择世界。GNRPA 有六次改变待选动作，五次改变最终选招。B、C 各有五局改走与 FanBudget 不同的路线，开始分歧的时点都是唯一一次干预。真实前缀从头打，无需强制准备牌。每个方案各自执行完整对局。[预先冻结方案](design.md) · [家族及种子](panel.json) · [19 对原始成绩](original/scores.csv)

| 单机真实选招成本，19 局 | 进程 CPU 合计 | 单局平均 CPU | 决策墙钟合计 | 非必选决策 P95 |
|---|---:|---:|---:|---:|
| F | 375.75 秒 | 19.78 秒 | 257.94 秒 | 2.66 秒 |
| B | 400.81 秒 | 21.10 秒 | 268.52 秒 | 2.91 秒 |
| C | 411.84 秒 | 21.68 秒 | 276.88 秒 | 2.77 秒 |

原版 rules-67 裁判核对 57 局、1,484 次合法动作及每个终分。三臂的软、硬超时数均为零。配对区间用 20,000 次重抽，在每个集合内先抽家族，再在家族内抽可用的同一牌序；缺失种子的家族只有一个原协议观测。CPU 合计含线程及 B 构提案花费，不含失败尝试。所测版本的完整对局 CPU 预算高于原算法。[原协议汇总](original/summary.json) · [逐局重放核验](original/stock-replay.json)

## 一个牌序上的原生错误

偶像之路 AS-FQ4W53WN 的首个预选种子 1502138296 上，FanBudget 在模拟后续打法时触发 rules-67 原生库未实现的全力姿态附魔。三臂都在实际第 3 次决策的公共前缀遇到这个错误。另一预选种子能完成。原协议在该组三臂均缺失终分。[原版异常栈](check-pending.log) · [B 异常栈](original/failure-B.log) · [C 异常栈](original/failure-C.log)

补充敏感性分析只在发生该附魔错误时执行当步已登记的合法动作，沿用进入该步的预算余额。这一处理单独记录。补跑的 F 在第 3 次决策回退，B、C 还在第 8 次决策的重规划中回退，两者都得 1,326,437 分，F 得 1,157,996 分。该局未完成一次有效重规划比较。[恢复规则](recover.py) · [恢复规则冻结记录](recovery/freeze.json)

| 纳入恢复局的全部 20 个配对牌序 | 等家族权重几何差 | 95% 区间 | 胜／平／负 |
|---|---:|---:|---:|
| B / F | +0.95% | −7.16% 至 +8.52% | 4／14／2 |
| C / F | +0.81% | −5.72% 至 +7.48% | 4／14／2 |
| B / C | +0.14% | −2.02% 至 +2.55% | 2／15／3 |

含补跑时 F、B、C 选招 CPU 合计分别为 559.76、591.99、602.47 秒。B 多用 5.76%；C 多用 7.63%。两臂在 14 局触发、其中 13 局完成四世界比较。原版裁判复核全部 60 局、1,664 次动作。B/C 区间变化也受到家族等权影响：新补入平局后，该家族原有的另一个种子只占该家族一半权重。[20 对原始成绩](with-recovery/scores.csv) · [敏感性汇总](with-recovery/summary.json) · [独立裁判核对](with-recovery/stock-replay.json)

## English

Across 19 complete paired natural deals in ten fresh families, a single replan with a retained GNRPA nomination (B) gained 1.21% against stock FanBudget (95% interval −6.93% to +8.66%) while using 6.67% more process CPU. Removing the nomination (C) yielded +0.13% against stock. Both policies completed their four-world comparison on all 13 activations. Six B menus changed and five produced different B/C moves. These estimates support retaining FanBudget as incumbent. The panel is small and contains exams from all five collections.

On the twentieth deal all original policies failed during an internal FanBudget simulation. A separate legal-incumbent recovery yielded a 20-deal gain of 0.95% for B versus stock plus the same error recovery (95% interval −7.16% to +8.52%). B/C was +0.14% (−2.02% to +2.55%). On the recovered deal both experimental arms also fell back during their intervention; its improvement cannot establish successful replanning. All 60 terminal scores in the sensitivity analysis were independently reproduced with the original rules-67 referee.
