# Starmine-X Iris · HIF 核心官网成绩

2026 年 12 月 16 日 11 时 04 分（香港时间）完赛。随后核对核心榜页面，Iris 第 1、Prism 第 2、原版 X 第 3。官网汇总文件中的 rank 是接口数组序号，页面名次见[榜单记录](display.json)。

[官网评测](https://gakumas.wiki/runs/template-hif-Starmine-X-Iris-yzhouwang-5f46be590ad4) · [核心榜](https://gakumas.wiki/sets/hif) · [逐局配对](paired.csv) · [官网汇总](hif.board.json)

工作站 RTX 5090，使用 lin_greedy，规则 v67，每步限时 10 秒。官网 120 题各 8 个保密牌序均已完赛。

| 相对上限 ± 标准误 | 平均分 | 每步 P50 / P95 | 每局思考 | 超时 / 出错 |
|---:|---:|---:|---:|---:|
| 60.37% ± 0.69 个百分点 | 873,771 | 119 ms / 1.85 s | 14.08 s | 1 / 0 |

共 30,876 步。AS-BZXB28YJ 的第 4 个牌序有一步被官网记为超时，最长一步 12.80 秒。AS-BYF8GGWR 的第 4 个牌序首次断连，随后在同一评测中补齐。960 份回执与官网计分完全一致。

## 同题同牌序对比

| 类型 | 局数 | Iris 几何分 | 平均分 | 对原版 X | 对 Prism |
|---|---:|---:|---:|---:|---:|
| 全部 | 960 | 356,855 | 873,771 | +2.28% | +2.11% |
| Sense | 224 | 244,769 | 546,304 | -0.69% | +0.61% |
| Logic | 472 | 338,827 | 833,587 | +0.98% | +1.92% |
| Anomaly | 264 | 539,105 | 1,223,468 | +7.31% | +3.73% |
| Anomaly 指针 | 176 | 610,376 | 1,332,970 | +9.30% | +4.31% |
| Anomaly 全力 | 88 | 420,558 | 1,004,463 | +3.44% | +2.58% |

几何分为正终分的几何平均。相对变化按双方都为正分的同题同牌序终分比取几何平均。胜平负计入全部对局。指针和全力为 Anomaly 的细分。

- 对 [Starmine-X](https://gakumas.wiki/runs/template-hif-Starmine-X-yzhouwang-2a701e54e25a)，464 胜、105 平、391 负，正分配对 960 局。
- 对 [Starmine-X Prism](https://gakumas.wiki/runs/template-hif-Starmine-X-Prism-yzhouwang-2d18c2808905)，493 胜、68 平、399 负，正分配对 960 局。
