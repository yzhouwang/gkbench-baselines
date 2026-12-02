# 首次动作分歧的独立牌序复核

在两条实战轨迹第一次作出不同选择的同一局面，分别强制执行各自选择。之后双方都由发布版 FanBudget 续打，使用相同的搜索预算余额。每一对共享一个新抽的牌序与游戏 RNG，验证中新发牌序独立于原对局和候选搜索。

## 样本与结果

预先固定的 HIF 面板有 12 题、24 个配对对局。已读取 24 对，其中 14 对全程同动作，10 对首次分歧通过匹配，0 对首次分歧被排除。本复核按事先冻结的顺序选择 8 个不同题族，各保留至多一个分歧。

排除原因可重叠。起始余额、结束余额、宽度、世界数、根候选菜单、未完成比较、此前或当步触发截止分别为 0、0、0、0、0、0、0 次。

| 每题族的新牌序 | 完整配对 | 先协调胜／平／负 | 等题族权重几何分数变化 | 题族聚类 95% 区间 | 同时重抽题族与牌序的 95% 区间 |
|---|---:|---:|---:|---:|---:|
| 4（预设主分析） | 32 | 6/8/18 | -11.40% | -21.21% 至 -1.37% | -23.01% 至 +0.49% |
| 8（含前 4，扩展） | 64 | 18/16/30 | -8.17% | -13.85% 至 -2.51% | -17.27% 至 +0.01% |

主分析共 32 对双方均得正分。每题族先取配对对数比分的均值，再对题族等权平均、指数还原。绝对终局分平均差为 -55,339，基准平均 500,768 分，先协调平均 445,429 分。

| 题号／牌序槽／决策下标 | 流派 | 动作（原→先协调） | 共用余额 | 已配对数 | 前 4 局 | 所有已配对 | 胜／平／负 |
|---|---|---|---:|---:|---:|---:|---:|
| AS-4G377XCN.1.t12 | 好调 | play 1 → drink 0 | 0 | 8 | -11.26% | -3.91% | 3/0/5 |
| AS-MH9GC58S.0.t5 | 干劲 | play 3 → play 4 | 0 | 8 | +11.03% | -6.94% | 4/0/4 |
| AS-EMJ6TDQ3.1.t25 | 全力 | play 2 → drink 0 | 16 | 8 | +0.00% | +0.00% | 0/8/0 |
| AS-4M43YAMC.0.t22 | 集中 | play 2 → play 0 | 0 | 8 | -5.37% | +1.53% | 4/0/4 |
| AS-7GKYBAW3.0.t8 | 强气 | drink 0 → play 3 | 0 | 8 | -36.78% | -19.85% | 3/0/5 |
| AS-GBQHME2Q.0.t28 | 好调 | play 0 → play 1 | 0 | 8 | -17.44% | -14.13% | 2/0/6 |
| AS-KETSQ8T3.0.t4 | 干劲 | play 0 → play 2 | 0 | 8 | -21.95% | -19.09% | 2/0/6 |
| AS-EHY27TNR.1.t26 | 全力 | play 1 → play 0 | 0 | 8 | +0.00% | +0.00% | 0/8/0 |

## 复现与适用范围

原牌序用原动作触发发布版续行，8/8 个局面复现逐步动作、搜索值、预算和终分。公开牌序审计在 0 个局面检测到需要保持的牌堆端点，0 个局面含端点放置或重排标记。新牌序的 128 条续行共用 15.9 个单核 CPU 分钟（未含重播核对、加载模型、重建状态）。

取样只包括首次分歧时预算与根候选匹配的局面。每个流派、题族和局面样本都很少，区间描述这批样本的不确定性。此处估计换第一步的效果；整场换算法的效果由另一项配对实战测量。这里采用 SDK 的条件抽牌并保留由 16 次探针识别的公开牌堆端点。随机插入导致的部分顺序约束可能无法完全复原。

## English summary

Forced first-action intervention on 8 eligible first-divergence states, one per HIF question family. Both alternatives use the same fresh deck, post-action bank, and frozen public FanBudget continuation. The predeclared 4-deck comparison has 32 pairs with a family-weighted geometric change of -11.40%. The expanded comparison includes the original four worlds. Results apply to matched eligible forks in this panel.

Files: `plan.json` (predeclared selection, seeds and estimand), `freeze.json` (source and native kernel digests), `paired.csv` (both scores on every new deck), `summary.json` (full screening and analysis), `rows/` (per-deck continuations and true-deal checks).


## 官方引擎独立回放

官方规则 67 原始内核复现 128 条新牌序轨迹、2,474 个合法动作和每条终分。两种动作的后续在 8/64 对中曾重新到达完全相同的原生局面、公开观测与决策下标。在 2,342 个有选择的后续步骤中，最多 96 步可通过复用同一后续省去；实际可复用还要求当时的预算余额一致。详见 [回放记录](replay.json)。
