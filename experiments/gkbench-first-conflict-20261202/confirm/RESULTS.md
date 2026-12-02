# 相近搜索预算下的 HIF 新牌序复验

同一批 12 个 HIF 题族，每个用 4 个新练习牌序，共 48 组完整的三臂对照。六种专精各有两个题族。每组的三个算法都在同一台机器上运行，每步两个原生线程，限时 10 秒。

| 同牌序比较 | 几何分数变化 | 分专精重抽题族的 95% 区间 | 同时重抽题族与牌序的 95% 区间 | 胜／平／负 | 算术均分变化 |
|---|---:|---:|---:|---:|---:|
| 主比较：先协调 10k / 原顺序 12k | -1.01% | -5.52% 至 +3.83% | -7.44% 至 +6.66% | 16/13/19 | +0.83% |
| 次比较：先协调 10k / 原顺序 10k | +1.07% | -2.26% 至 +4.54% | -5.97% 至 +9.62% | 11/27/10 | +0.76% |

几何分数变化只计同局双方均得正分的配对。主、次比较分别有 48、48 对进入统计。每个区间使用 20,000 次重抽。

| 机器／策略 | 局数 | 决策 CPU 秒 | 决策耗时之和（秒） | 原生扩展 | 软／硬截止次数 | 终局均分 |
|---|---:|---:|---:|---:|---:|---:|
| Yuzhous-MacBook-Pro.local / base | 24 | 386.3 | 256.5 | 417,500,503 | 0/0 | 601,058 |
| Yuzhous-MacBook-Pro.local / first | 24 | 469.8 | 324.4 | 506,489,714 | 0/0 | 602,640 |
| Yuzhous-MacBook-Pro.local / base12 | 24 | 433.3 | 286.4 | 484,487,813 | 0/0 | 566,138 |
| SuperX-Workstation / base | 24 | 506.7 | 232.1 | 469,685,116 | 0/0 | 466,391 |
| SuperX-Workstation / first | 24 | 593.6 | 293.4 | 566,386,267 | 0/0 | 472,919 |
| SuperX-Workstation / base12 | 24 | 567.7 | 262.9 | 566,054,706 | 0/0 | 500,600 |

12k 对照将单次原生提案上限增加 20%，由第一轮测得的算法额外开销决定。原生搜索可能提前停下，具体消耗也取决于策略选了哪些动作。以下为实际用量。

| 主机 | 先协调 10k / 原顺序 12k CPU | 先协调 10k / 原顺序 12k 扩展 | 先协调 10k / 原顺序 10k CPU |
|---|---:|---:|---:|
| Yuzhous-MacBook-Pro.local | 1.084× | 1.045× | 1.216× |
| SuperX-Workstation | 1.046× | 1.001× | 1.171× |

决策 CPU 时间由策略子进程逐步汇总，含原生线程执行时间；决策墙钟时间包含各次决策请求与应答，同组三臂均在同一台机器，未计模型加载与跨机传输。两台机器分配到不同题族，机器间原始秒数不可用于推算硬件加速比。硬截止会中止进程，缺失的当步 CPU 用量无法恢复。

12k 策略的 92,704 次原生提案调用均记录所请求的 12,000 扩展上限。其中 87,373 次实际扩展超过 10,000，5,331 次在 10,000 以下结束。单凭提前结束计数无法区分精确残局和其他停止规则。

独立使用官方 rules 67 原始内核，核对 144 局的 4,659 个合法动作并逐局复现终分。每条回执含模型、公共策略源码清单及运行时 SHA。所用题族与第一轮相同，本轮检验新牌序上的表现。

## English summary

On 48 held-out deals across 12 repeated HIF families, first-conflict reconciliation at a 10k native transition cap scored -1.01% against the original backup order at 12k and +1.07% against the original at 10k. The 12k cap approximates the prior measured compute difference. Each complete triple used one machine, and all final scores were independently replayed with the stock rules-67 engine.

[冻结面板与假设](panel.json) · [逐局三臂分数](scores.csv) · [统计与计量](summary.json) · [原始内核逐局复核](stock-replay.json)
