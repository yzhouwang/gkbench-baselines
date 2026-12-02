# 三种公开续行的开发核验

在此前研究过的五个准备画面上固定准备首步，使用原 HIF 规划器相同的三个发现世界与两步规则。重建的每一条规则、条件历史、卡牌特征和动作意图都与旧归档逐项相同。每个画面随后到达一次可选决策。

A 执行此时匹配的旧规则，遇到缺失则回到 UINet。B 保留 UINet 第一招，为另一条合法规则提示留下第二个候选席位。提示缺席或与第一招相同时采用普通前两名。C 始终采用 UINet 前两名。B、C 都在四个新抽样世界上按相同 UINet 公开策略逐步执行到终局，按两个世界一块更新胜者。只有完整块参与比较。各臂独立计时、独立建缓存，平手时保留 UINet 第一招。

每个画面各重复两遍，第二遍颠倒 B、C 的执行先后。全部 20 次 replan 均在限时内完成四个世界。两遍 A、B、C 最终动作全部复现。

| 五个开发局面，两个线程 | B 进程 CPU 秒 | C 进程 CPU 秒 | B / C 变化 | B 单独承担准备时构图成本后的变化 |
|---|---:|---:|---:|---:|
| 第一遍 | 13.78 | 14.36 | −4.03% | −0.45% |
| 倒序第二遍 | 21.49 | 22.15 | −2.97% | +0.18% |
| 合计 | 35.27 | 36.51 | −3.38% | −0.07% |

另取相同画面并交替运行原 FanBudget 与两档重搜。原版初始信用固定为 0，每次原生提案上限 10,000 个转移。五局面累计 CPU 分别为 **3.39 秒**（FanBudget）、**8.64 秒**（B、两个世界）、**17.72 秒**（B、四个世界）。四世界 B 相对原版耗用 **5.22 倍 CPU**；在此样本可校准的是 B/C 之间的成本。正式对照的实耗需另计。共享机器负载不同导致两轮绝对秒数不同。五个开发画面只用来校准和核验代码。

[第一遍记录](development-controllers-4w.json) · [倒序与旧规则核验](development-controllers-4w-reversed.json) · [原版成本锚点](development-anchor.json) · [实现](controllers.py) · [回归检查](test_controllers.py)

On five archived development screens, replaying both measurement orders reproduced every contender’s decision and the historical GNRPA response rules. Total replanning CPU differed by 3.38% between B and C. In a separate crossover on the same screens, four-world B used 5.22 times the CPU of stock FanBudget with a zero starting bank.
