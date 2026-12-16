# Starmine-X Iris 和 Prism 的官网对比

2026 年 12 月 16 日，工作站 RTX 5090，GKBench v67 保密牌序，每步 10 秒。Iris 使用 HIF 的 lin_greedy 权重。官网核收 412/413 局，0 步超时。

官网没有为这三个集合另列核心题单。本次按 Prism 题号及牌序数运行，覆盖 N.I.A 全部 39 题、初全部 48 题和偶像之路 163 题中的 161 题。偶像之路沿用 Prism 的 161 题范围，按公开偶像卡 ID 选择混合专家及 Racing 预算。

| 集合 | Iris 局数 | Prism 相对上限 | Iris 相对上限 | 变化（百分点） | Prism 均分 | Iris 均分 | Iris 每局思考 | 超时 / 出错 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [N.I.A](https://gakumas.wiki/runs/template-nia-Starmine-X-Iris-yzhouwang-ed43c9920f09) | 156/156 | [69.64%](https://gakumas.wiki/runs/template-nia-Starmine-X-Prism-yzhouwang-9e88e01fa9b2) | 70.30% | +0.66 | 388,333 | 387,937 | 14.83 s | 0 / 0 |
| [初](https://gakumas.wiki/runs/template-hajime-Starmine-X-Iris-yzhouwang-d079d3aacd9b) | 96/96 | [88.62%](https://gakumas.wiki/runs/template-hajime-Starmine-X-Prism-yzhouwang-270e60c8a00d) | 86.39% | -2.23 | 104,131 | 83,403 | 5.05 s | 0 / 0 |
| [偶像之路](https://gakumas.wiki/runs/template-idolroad-Starmine-X-Iris-yzhouwang-2a0bceb06b4a) | 160/161 | [69.78%](https://gakumas.wiki/runs/template-idolroad-Starmine-X-Prism-yzhouwang-d0053b3bbcea) | 71.49% | +1.71 | 963,138 | 965,300 | 12.24 s | 0 / 0 |

2026 年 12 月 16 日核对官网显示名次，Iris 和 Prism 在 [N.I.A](https://gakumas.wiki/sets/nia) 分别为第 2 和第 3，在[初](https://gakumas.wiki/sets/hajime) 为第 3 和第 1，在[偶像之路](https://gakumas.wiki/sets/idolroad) 为第 2 和第 3。原始回执的 rank 是接口数组序号。

合计每局思考时间从 9.54 秒增至 11.55 秒。官网相对上限按每版自己的正分记录计算，初的两版分母不同。

## 相同题目、相同牌序的终分比较

| 集合 | 配对 | 双方正分 | 配对几何变化 | 按题重抽 95% 区间 | 胜 / 平 / 负 |
|---|---:|---:|---:|---:|---:|
| N.I.A | 156 | 156 | +0.95% | -2.25% 至 +4.38% | 71 / 15 / 70 |
| 初 | 96 | 95 | -1.17% | -4.20% 至 +1.63% | 16 / 66 / 14 |
| 偶像之路 | 160 | 160 | +2.44% | -0.89% 至 +5.90% | 78 / 9 / 73 |
| 合计 | 412 | 411 | +1.03% | -0.88% 至 +3.01% | 165 / 90 / 157 |

每个双方正分的共同牌序等权，取 Iris 与 Prism 终分之比的几何平均再减一。胜平负含零分局。区间在每个集合内按题有放回重抽 10,000 次，每题保留全部正分配对。合计为这三个集合的配对统计，官网没有给它单独排名。

- 偶像之路 AS-DKZPWSS9（牌序下标 0）在 Iris、Prism 缺项，未参与配对。
- 初 AS-JADRCWFC（牌序下标 1）的 Iris / Prism 分数为 18 / 0，只计均分和胜平负。
- AS-DKZPWSS9 的 Iris 评测尝试 4 次，均由原版 v67 裁判返回 NativeUnsupported，保留缺项。

偶像之路 AS-FQ4W53WN 的首批模拟不完整，随后在工作站的 wl2 模拟中遇到 NativeUnsupported。仅续跑该未计分的格子。Racing 在缺少完整改选数据时保留网络首选 3 次，wl2 模拟异常时使用最近记录的合法候选 1 次。官网已受理，纳入配对。未改权重、v67 裁判或此前已受理的成绩。

初的 AS-HSAEP7SF 两局合计少 1,749,830 分，占全部 96 局净差的 87.9%。

[逐局对照](paired.csv) · [分类型统计](stats.json) · [冻结题单](scope.json)
