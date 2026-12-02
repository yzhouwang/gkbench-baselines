# 根动作与执行后续规则的分解 / Root and suffix intervention

五臂比赛结束、看到完整规划的得分下降后追加这一实验。对相同的 HIF 12 个家族、48 个牌序，新的对照组仍按原规划器评估和选择完整计划；真正出牌时只执行计划的第一步，之后两个决策固定使用原始公开 UINet。下一次重搜以自身实际局面为准。每组和主实验使用同一机器与截止时间。

| 比较 | 几何比分变化 | 家族及牌序 95% 区间 | 胜／平／负 |
|---|---:|---:|---:|
| 规划器选根＋贪心续行 / 全程贪心 | -6.33% | -14.83% 至 +2.90% | 16／6／26 |
| 完整规划 / 规划器选根＋贪心续行 | -15.34% | -23.42% 至 -7.13% | 11／4／33 |
| 完整规划 / 全程贪心 | -20.70% | -29.87% 至 -11.17% | 9／3／36 |

同一牌序的两段比分相乘得到整局比分。第一段包含用少量验证牌序选根，并用贪心执行后续；第二段包含执行条件规则及随后重搜时到达不同状态的交互。两组都保留同样的规划周期。

首个搜索根动作、所选计划信息及验证计数在 48/48 局相符，共同历史上全部 131 个搜索根逐项相符。44 局首次分歧发生在执行后续规则，4 局完整动作轨迹相同。 stock 裁判复现 48 局和 1,587 个动作，1,040 个后续动作另由原发布版 UINet 逐项核对。

新对照累计进程 CPU 988.9 秒，累计决策墙钟 1005.1 秒，软／硬截止 0/0。每个题族四个牌序；区间与主报告使用相同的 20,000 次按专精分层的配对家族、牌序重抽。

## English

All 48 new control games retained the complete planner for root selection and used released UINet on both real follow-up decisions. The geometric score change was -6.33% for roots relative to continuous greedy play, and -15.34% for executing the original planned suffix relative to this root-only policy. This decomposition is exploratory.

[完整分数](scores.csv) · [裁判和首分歧凭证](summary.json) · [追加方案](PROTOCOL.md)
