# FanBudget 常数调参与前沿续篇（2026-12-03/04）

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

## 续篇：调参之后的前沿（2026-12-04）

在 `low-seq-z2+ord-32` 之上改算法本身：同样的 CPU 能否得分更高，或同样的得分能否用更少 CPU。各臂的设置、通过线与预测都在其对局之前登记（[先导计划](PILOT.md)，附录 1–8）。结论见[备忘](FRONTIER.md)，图见 `frontier/results/frontier.html`，运行记录在 [RUNS.md](RUNS.md) 的 “Frontier pilot” 部分。

| CPU（× 调参后） | 臂 | C1（4,185 副） | C2（HIF 核心 774 副，留出题族） |
|---|---|---|---|
| 0.33 | N4：B 的竞速，去掉对齐步骤 | +1.85% [+0.26, +3.53] | −1.64% [−4.96, +1.86] |
| 0.46 | S2：B 的竞速，加复用与早停 | +2.16% [+0.49, +3.96] | +0.45% [−2.95, +4.09] |
| 0.47 | N3：A 的竞速，去掉对齐步骤（唯一的确认臂） | +3.63% [+1.92, +5.50] | −2.18% [−5.49, +1.23] |
| 0.67 | B：竞速，8+8+8 个世界 | +3.59% [+1.81, +5.58] | −0.44% [−3.99, +3.25] |
| 0.85 | N5：A 的竞速，32+32 个世界，去掉对齐步骤 | +4.71% [+3.05, +6.49] | +0.21% [−3.60, +4.04] |
| 1.05 | A：竞速，三个候选，16+16 个世界 | +4.88% [+3.25, +6.57] | +0.47% [−2.76, +3.93] |

- **竞速：** 加入第三个候选走法，以候选网络的概率为先验。它在 C1 上明显得分，但在 C2 的留出题族上没有出现。
- **C2 的结论：** 全部不确定，区间约 ±3.4 点。
- **对齐步骤：** 它让显示同一画面的世界走同一步。去掉它，CPU 减半，在竞速中损失 1.2–2.6%。确认臂 N3 在 C2 上的点估计低于调参后，未达预设线。
- **两组数据都留下的候选，在 CPU 一侧：** S2 在 C1 上以约 0.46 倍 CPU 得分高于调参后，在 C2 上点估计与之持平。但 C2 的区间不能排除超过其 −1.5% 预设线的损失，需要在新种子上确认。
- **按点估计排序（未检验）：** C1 上没有被更便宜的臂超过的是 N4、S2、N3、R2、N5、A；C2 上是 N4、S2、A。
- **其他臂：** 复用、选择性复用、只在所有未结束世界同屏时对齐等，见备忘第 6.1 节。
- **区间：** 共 12 个臂在 C1 上、6 个在 C2 上，区间均为名义值。
- **C1 的读法：** 每副取对数分数比，在题族内平均；集合内题族等权，五个集合等权。区间先重采题族，再重采题族内的牌序。
- **C2 的读法：** 每副等权，区间先重采题目，再重采牌序。
- **代价与复核：** 续篇连同调参共用 789.1 工作站等效 CPU 小时，上限为 800。Astra 6.2 high 只读复核了备忘两轮，另复核了附录 8，答复在 `reviews/` 中，均未改变结论。
- **未做的事：** 没有训练或改动模型，没有创建网站评测。

## 存档说明

**来源：** 本目录取自研究仓库提交 `e98876f` 的已跟踪文件（上一版存档取自 `b26f02e`），去掉了复核打包脚本，因为它列出了私有名称。

**替换：**
- 私有核心的名称与路径、机器名、地址、密钥和其他会话的编号换成了尖括号占位符。
- 用户的聊天原话改为转述。

**与原始提交的差异：**
- 共有 40 个文本文件与原始提交不同。其中 `fbtune/play.py`、`fbtune/search.py`、`fbtune/common.py` 的哈希不再等于 `config/final-setting.json` 的记录。
- 判定 JSON、任务清单（`stages/`）和单元文件（`units/`）未改动。

**对局行：**
- `evidence.tar.gz`：确认、S2、第 0 步、计时和尾部面板的对局行。
- `raw-evidence.tar.gz`：S1 的对局行。
- `frontier-evidence.tar.gz`：续篇各臂在 C1 与 C2 上的对局行，以及计时样本。
- `evidence.tar.gz` 比上一版多了 3 个文件，是续篇在 Colab 上做的一致性检查，位于第 0 步目录。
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

**Frontier follow-up (12-04):**
- **Question:** changes to the algorithm on top of `low-seq-z2+ord-32`, for more score at the same CPU or the same score for less. Each arm's setting, bar and prediction were registered before its games (PILOT.md, addenda 1–8). The memo is FRONTIER.md and the chart is `frontier/results/frontier.html`.
- **The race:** a third candidate move, raced under a prior from the proposer. On C1 it gained +4.88% [+3.25, +6.57] at 1.05 × the tuned setting's CPU (A) and +3.59% at 0.67 × (B).
- **On C2** (the HIF core's held-out families, 774 deals) the race's gain did not appear: A +0.47%, B −0.44%. Every C2 verdict is inconclusive, and the intervals are about ±3.4 points.
- **The reconciling step:** dropping it halves the CPU and costs 1.2 to 2.6% in the races. N3, the one confirmatory arm, scored +3.63% on C1 at 0.47 ×, but −2.18% [−5.49, +1.23] on C2, below its bar.
- **The candidate left by both sets is on the CPU axis:** S2, B's race with reuse and an early stop, gained +2.16% [+0.49, +3.96] on C1 at 0.46 ×. On C2 it scored +0.45% [−2.95, +4.09], an interval that admits a loss beyond its −1.5% bar, so it needs a confirmation on new seeds.
- **Arms ranked by points only (not tested):** the arms no cheaper arm beats are N4, S2, N3, R2, N5 and A on C1, and N4, S2 and A on C2.
- **Scores:** on C1 they are collection-equal means of the log score ratio, with families then deals resampled. On C2 each deal counts equally, with questions then deals resampled. All intervals are nominal.
- **Cost and reviews:** the follow-up and the tuning together used 789.1 of the 800 workstation-equivalent CPU-hours allowed. Three Astra reviews were answered, with no verdict changed.
- **Not done:** no model was trained or changed, and no hosted evaluation was created.

**Archive notes:**
- The files are the study's tracked files at `e98876f`, redacted as described above (the previous archive was of `b26f02e`).
- The game rows are in `evidence.tar.gz`, `raw-evidence.tar.gz` and `frontier-evidence.tar.gz` (the frontier pilot's arms on C1 and C2, and its timing samples) as plain `.jsonl`, with `host` mapped to the machine's role.
