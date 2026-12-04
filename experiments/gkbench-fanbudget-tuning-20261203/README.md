# FanBudget 常数调参（2026-12-03/04）

用成对本地对局调整 FanBudget 手设的常数，选出一个设置，再在未用过的牌序上确认一次。设计、通过线和读法在第一局之前固定（[计划](PLAN.md)，含修订 1 与 A12–A15）。全部操作见[运行记录](RUNS.md)，结论见[报告](REPORT.md)。

- **选中的设置：** `low-seq-z2+ord-32`。低预算时用顺序规则（z 2），普通与富余世界数和银行收入加倍。它在 E2 练习牌序的 2,560 副上选出：先做 S1 筛选，再进 S2，最后做两水平析因。
- **确认：** 截至 08:00 硬停止，取各集合的完整前缀。

| 确认比较 | 结果 [95%] |
|---|---|
| C1：调参后对原版，均用 UINet 2.1。调参题目的新种子，4,185 副，每集合 837 副 | **+2.50%** [+1.01, +4.09] |
| C2：同上。HIF 核心，774/960 副，按牌序等权 | +3.34% [+0.98, +5.81]；题族等权时 [−0.09, +7.07] |
| C1：调参后 + UINet 2.2 对原版 + UINet 2.1 | +3.78% [+2.04, +5.64] |
| C1：调参后 + UINet 2.2 对调参后 + UINet 2.1 | +1.25% [+0.20, +2.36] |

- **发布判断：** 达到预设的“值得发布”线，即点估计 ≥ +1%，下界 > 0。
- **未测部分：** 没有原版 + UINet 2.2 的对照，所以 2.2 之下的调参收益未测。
- **代价：** 每个决策的 CPU 约为原版的 1.74 倍，最慢一步 6.5 秒（B 类）。
- **收益来源：** 在调参牌序上，大部分收益来自 ord-32；确认只测了组合设置。筛选中，单独改动任何一个常数都没有收益。
- **预测：** 1 不确定（只看点估计会判为不成立）；2a、2b 不确定；3 不成立；4 不确定，因为它的次要臂在硬停止前没有打到。
- **其他：** 冻结检查 65 局中 0 局不同。整个研究约 400 CPU 小时。没有在网站上创建或提交任何评测，托管运行需要用户本人确认。

**复核：** Astra 6.2 high 只读复核了两轮，均未发现错误结果或结论。第一轮：[复核](reviews/results-review-pass1-astra.md)、[答复](reviews/results-review-pass1-answers.md)；第二轮：[复核](reviews/results-review-pass2-astra.md)、[答复](reviews/results-review-pass2-answers.md)。

## 存档说明

**来源：** 本目录取自研究仓库提交 `b26f02e` 的已跟踪文件，去掉了复核打包脚本，因为它列出了私有名称。

**替换：**
- 私有核心的名称与路径、机器名、地址、密钥和其他会话的编号换成了尖括号占位符。
- 用户的聊天原话改为转述。

**与原始提交的差异：**
- 共有 26 个文本文件与原始提交不同。其中 `fbtune/play.py`、`fbtune/search.py`、`fbtune/common.py` 的哈希不再等于 `config/final-setting.json` 的记录。
- 判定 JSON、任务清单（`stages/`）和单元文件（`units/`）未改动。

**对局行：**
- `evidence.tar.gz`：确认、S2、第 0 步、计时和尾部面板的对局行。
- `raw-evidence.tar.gz`：S1 的对局行。
- 每行的 `host` 换成了机器角色（`workstation`、`mac`、`laptop`、`colab-…`），分数、动作和计时不变。
- 只保留完整的 gzip 成员，与分析读取的相同。
- 包内是解压后的 `.jsonl`，路径沿用原来的 `out/` 布局。分析代码读的是 `.jsonl.gz`，重算前需逐个 gzip 压缩。

## English

**Setting and confirmation:**
- FanBudget's hand-set constants were tuned with paired local games. One setting, `low-seq-z2+ord-32`, was chosen on 2,560 E2 deals. It uses the sequential low-budget rule and doubles the ordinary and rich world counts and the bank income.
- It was confirmed once, on untouched deals cut at the run's 08:00 hard stop.
- On C1 it gains **+2.50% [+1.01, +4.09]** over the control, on 4,185 deals that are new seeds of the tuning questions. This meets the preset bar for shipping.
- On the HIF core (774 of 960 deals) it gains +3.34% [+0.98, +5.81] when each deal counts equally. With families weighted equally the interval is [−0.09, +7.07].

**UINet 2.2:**
- With UINet 2.2 as proposer, the tuned constants gain +3.78% over the control with 2.1, and +1.25% over the tuned constants with 2.1.
- No control arm with 2.2 was played.

**Cost and predictions:**
- The setting costs about 1.74 × the control's CPU a decision, and its slowest step was 6.5 s.
- Predictions: 1 inconclusive, 2a and 2b inconclusive, 3 fails, 4 inconclusive (its secondary arm was not reached).
- No hosted evaluation was created; one needs the user's own confirmation.

**Archive notes:**
- The files are the study's tracked files at `b26f02e`, redacted as described above.
- The game rows are in `evidence.tar.gz` and `raw-evidence.tar.gz` as plain `.jsonl`, with `host` mapped to the machine's role.
