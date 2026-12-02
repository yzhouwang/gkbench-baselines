# HIF 独立计时 / HIF paired timing

依预先选定的题族交替运行两种算法，每种算法使用两个原生线程。LAN 以单工人顺序运行三对。Mac 的三对在其他任务同时占用机器时取得，另列供参考。以下墙钟采用裁判记录的各步决策耗时之和，CPU 采用策略进程的累计用时。

| 环境 | 算法 | 完整局数 | 决策数 | 决策墙钟（秒） | CPU（秒） | 每步 P95（秒） |
|---|---|---:|---:|---:|---:|---:|
| LAN | FanBudget | 3 | 122 | 43.30 | 96.11 | 0.917 |
| LAN | 公共续行提名 | 3 | 125 | 53.48 | 114.94 | 1.091 |
| MAC | FanBudget | 3 | 84 | 34.75 | 45.32 | 0.961 |
| MAC | 公共续行提名 | 3 | 87 | 59.23 | 65.99 | 1.988 |

| 环境 | 配对题目 | 挑战者相对墙钟变化 | 挑战者相对 CPU 变化 | 软截止／硬超时（双方合计） |
|---|---|---:|---:|---:|
| LAN | AS-SR4CVY54, AS-3TJXEB7T, AS-2YDHZV2T | +23.51% | +19.59% | 0／0 |
| MAC | AS-98XVFQ2X, AS-BSD63849, AS-YJPHF48J | +70.44% | +45.62% | 0／0 |

全部 12 局的动作逐步在原版 rules 67 引擎复盘，终局分数与每份回执一致。复盘核心 SHA-256 为 `4aade8e9d068f494fbcd098f6d73cbb6b5ebe4f619f3751ff75abcce4789217c`。三对 LAN 用于独立计时，样本只覆盖三个题族。

Three preselected LAN pairs ran consecutively on one worker with two native threads per policy. The three Mac pairs ran under shared load. Wall time sums referee-measured decisions. All 12 action traces reproduced on the stock rules 67 engine.
