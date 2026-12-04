# GKBench 本地实验 · 2026-12-02

这十项研究以 rules 67 和提交 `36c111f` 中的 FanBudget 为参照。结果来自本地练习牌序。各行的样本、算力、计分口径和置信区间见对应报告。同一批配对在总报告和专项报告中可能重复出现。已完成的比较支持继续使用原版 FanBudget。

| 研究 | 范围与结果 |
|---|---|
| [首次分歧先协调](gkbench-first-conflict-20261202/README.md) | 在第一处分歧先协调两个候选再比较。48 副新牌序上较原版 +1.07%，较提高搜索预算的原版 −1.01%，两个区间均跨零。 |
| [公共续行策略与条件规划](gkbench-public-continuation-20261202/README.md) | 从同牌序的动作分差学习，再用公共策略走后续。HIF 的 12 个留出题族上，模型加规划较 FanBudget −18.71%。 |
| [扩大根候选](gkbench-fan-challenge-20261202/RESULTS.md) | 加入 GNRPA 提名。在 HIF 的 24 个题族、192 对完整对局中，184 对双方正分的几何比分为 +2.15%，区间跨零。 |
| [Anomaly 专项复验](gkbench-anomaly-confirm-20261202/match/RESULTS.md) | 强气与全力各 16 个新题族，256 对牌序，专项扩招较 FanBudget +1.73%，97.5% 区间跨零。该批成绩同时列入扩招总报告。 |
| [最后四回合验证](gkbench-fan-validated-20261202/RESULTS.md) | 用独立牌序和公开续行筛选候选。两个开发面板分别为 +3.52%、−0.78%，未进入预留的跨集合验证。 |
| [准备牌后的重规划](gkbench-replan-ablation-20261202/RESULTS.md) | 固定首步和后续玩家，比较重搜时保留 GNRPA 提示与仅用网络两招。80 个预选开局中改选 4 次，自然后缀比分 −1.25%，条件后缀 +0.33%。 |
| [重洗抽牌罚项](gkbench-information-penalty-20261202/RESULTS.md) | 校准系数在首批 70 对牌序上为 +9.63%。另外 25 个题族、100 对新牌序为 −0.64%，95% 区间 −8.25% 至 +7.74%。 |
| [固定卡价](gkbench-draw-value-20261202/RESULTS.md) | 同一公开续行交换两张牌、学习终分差。五个集合的 186 对牌序上 +4.06%，95% 区间 −1.44% 至 +10.43%，决策 CPU −0.62%。 |
| [局面卡价与 UINet 对照](gkbench-context-draw-20261202/RESULTS.md) | 在上述 31 个留出题族更换全部 186 副牌序。局面卡价较原版 −0.87%，固定卡价 +2.25%，两者区间均跨零。分别检测了候选提名、公开续行和推理耗时。 |
| [工作站 2B 先导对照](gkbench-2b-check-20261202/RESULTS.md) | 按用户要求停止。v3、v6a、cont3 在同一副初与同一副 HIF 上各走到终局，共 6 份正式格式的终分。v6a 在这两副上均为三个 2B 中最高。HIF 衡量跨赛制迁移。 |

### 2026-12-03 · UINet 2.2 与规模先导

[UINet 2.2 重训](gkbench-uinet22-20261203/README.md)：保持 2.1 结构，用 FanBudget 自身对局的公平 16 世界标签微调三个成员。留出题族上 FanBudget(2.2) 较 FanBudget(2.1) +1.49% [+0.45, +2.51]（5,120 对牌序），单网络 +6.09%，预设五条通过线全部达到。HIF 核心 120 题的本地 480 局上，单网络 −0.74%、FanBudget +0.71%，区间均跨零，看不出可测提升。发布版仍用 2.1，权重未发布。

[规模先导](gkbench-uinet22-20261203/PILOT_REPORT.md)：用 FanBudget 自身动作作复制标签（316,375 个决策），从零训练 27.4M 与 5.35M 网络。单独贪心时大网络 +4.42% [−0.13, +10.61]，预设线下为不确定；两者都明显弱于 2.1 单独（E2 −9% 至 −14%）。以 2.1 成员为起点的微调在 E2 上 +5.49%，在 HIF 核心上 −3.4%，作为 FanBudget 的候选网络 −0.91%。不建议从零训练 20M 级网络；权重未发布。

### 2026-12-04 · FanBudget 常数调参

[常数调参](gkbench-fanbudget-tuning-20261203/README.md)：用成对本地对局调整 FanBudget 的手设常数。在 E2 的 2,560 副练习牌序上选出 `low-seq-z2+ord-32`：低预算时用顺序规则，普通与富余世界数和银行收入加倍。在未用过的牌序上确认一次：C1 的 4,185 副较原版 **+2.50%** [+1.01, +4.09]，达到预设的发布线。HIF 核心 774 副上，按牌序等权为 +3.34% [+0.98, +5.81]，题族等权时区间 [−0.09, +7.07] 跨零。换用 UINet 2.2 作候选网络时，较原版 + 2.1 为 +3.78%，较调参后 + 2.1 为 +1.25%。每个决策的 CPU 约为原版的 1.74 倍。未创建网站评测；托管运行需要用户本人确认。S1 的对局行在 `raw-evidence.tar.gz`，其余在 `evidence.tar.gz`。

### 2026-12-04 · 调参之后的前沿

[前沿续篇](gkbench-fanbudget-tuning-20261203/README.md)：在 `low-seq-z2+ord-32` 之上改算法本身。

- **竞速：** 以候选网络为先验，赛跑第三个候选走法。在 C1 的 4,185 副上，较调参后 +4.88% [+3.25, +6.57]，CPU 为调参后的 1.05 倍（A）；或 +3.59%，CPU 0.67 倍（B）。在 HIF 核心留出题族的 774 副（C2）上，这一收益没有出现：A +0.47%，B −0.44%。
- **对齐步骤：** 去掉它，CPU 减半，在竞速中损失 1.2–2.6%。唯一的确认臂 N3 在 C1 上 +3.63%（0.47 倍 CPU），在 C2 上 −2.18% [−5.49, +1.23]，未达预设线。
- **C2 的结论：** 全部不确定。
- **两组都留下的候选：** S2（B 的竞速加复用与早停）以 0.46 倍 CPU 在 C1 上 +2.16% [+0.49, +3.96]，在 C2 上 +0.45% [−2.95, +4.09]，需在新种子上确认。
- **其他：** 未创建网站评测。各臂的对局行在 `frontier-evidence.tar.gz`。

## 还原实验记录

较早研究的批量原始记录保存在各自的 `evidence.tar.gz` 中。局面卡价研究与常数调参的 S1 使用 `raw-evidence.tar.gz`，前沿续篇使用 `frontier-evidence.tar.gz`。包内路径均相对于所属研究。使用包含此索引的本地提交，在仓库根目录运行下面的示例。它会创建全新的临时目录，按原工作区的同级关系放置基线和实验，只还原 Git 内的文件。

```sh
set -eu
revision=$(git rev-parse HEAD)
git cat-file -e "$revision:experiments/README.md"
work=$(mktemp -d "${TMPDIR:-/tmp}/gkbench-dec02.XXXXXX")
git archive --format=tar "$revision:experiments" -o "$work/experiments.tar"
tar -xf "$work/experiments.tar" -C "$work"
python3 "$work/verify_checkpoint.py"
python3 "$work/gkbench-2b-check-20261202/check_archive.py"
mkdir "$work/gkbench-baselines-release"
git archive --format=tar -o "$work/baselines.tar" "$revision" algorithms runtime tools requirements.txt
tar -xf "$work/baselines.tar" -C "$work/gkbench-baselines-release"
python3 - "$work" <<'PY'
import sys
import tarfile
from pathlib import Path

workspace = Path(sys.argv[1])
bundles = list(workspace.glob("gkbench-*/evidence.tar.gz"))
bundles.extend(workspace.glob("gkbench-*/raw-evidence.tar.gz"))
bundles.extend(workspace.glob("gkbench-*/frontier-evidence.tar.gz"))
for bundle in sorted(bundles):
    with tarfile.open(bundle, "r:gz") as archive:
        archive.extractall(bundle.parent, filter="data")
print(workspace)
PY
```

示例使用 Python 3.12+。从可信的本地提交提取证据即可查阅原始记录。重新运行评测还需要相应脚本引用的 12 月 1 日同级研究目录，以及封存版本的 GKBench SDK、rules 67 引擎、主数据与原生库。神经网络实验还需要各自的冻结权重。历史脚本和哈希用于追溯当时的环境。2B 试验保持停测状态。

## English

These ten local rules-67 studies use the FanBudget release at `36c111f` as their reference. The matched results support retaining it. The expanded-menu summary includes the same 256 pairs as the separate Anomaly confirmation. Each report gives its own denominator, score metric and compute setting.

| Study | Finding |
|---|---|
| First-conflict backup | Coordinating both alternatives at the first conflict gained 1.07% on 48 fresh deals and lost 1.01% against a higher-budget reference. Both intervals included zero. |
| Public continuation | A learned continuation plus conditional planning lost 18.71% to FanBudget on 12 held-out HIF families. |
| Root menu expansion | GNRPA nominations gained 2.15% on 184 positive-score pairs out of 192 paired HIF games. The interval included zero. |
| Anomaly confirmation | Expansion gained 1.73% on 256 fresh deals from 32 HIF families. The 97.5% interval included zero. |
| Four-turn validation | Screening late-game alternatives on independent decks gained 3.52% on one development panel and lost 0.78% on the next. The reserved confirmation panel remained unused. |
| Replanning after setup | With the setup and final continuation fixed, retaining a hint changed four choices in 80 prespecified openings. The contrast was −1.25% on natural suffixes and +0.33% on independently sampled suffixes. |
| Recycle penalty | The calibrated penalty gained 9.63% on the initial 70 paired deals and lost 0.64% on 100 deals from a separate set of 25 families. |
| Static draw value | Learning from paired card swaps gained 4.06% on 186 paired deals, with a 95% interval of −1.44% to +10.43% and 0.62% lower decision CPU. |
| Contextual draw value | All 186 deals were renewed within the same 31 families. Contextual pricing scored −0.87% against stock FanBudget and static pricing +2.25%. Both intervals included zero. The study also isolates UINet's proposal, continuation and latency roles. |
| Workstation 2B pilot | The user stopped the pilot after all three Qwen checkpoints finished one Hajime and one HIF deal each. V6a led the three on those two deals. HIF tested transfer to another format. |

**2026-12-03 · UINet 2.2 and the size pilot.** [Retraining FanBudget's proposer](gkbench-uinet22-20261203/README.md) with fair 16-world labels from FanBudget's own play passed all five preset bars on held-out families (FanBudget(2.2) vs FanBudget(2.1) +1.49% [+0.45, +2.51] on 5,120 paired deals; the network alone +6.09%). A local round of 480 practice deals on the 120 HIF core questions showed no measurable upgrade (−0.74% alone, +0.71% inside FanBudget, both intervals including zero). The release keeps 2.1; the weights are not published. A [size pilot](gkbench-uinet22-20261203/PILOT_REPORT.md) trained 27.4M and 5.35M networks from scratch on 316,375 FanBudget-copy decisions: the larger one was +4.42% [−0.13, +10.61] as a greedy player, inconclusive under the fixed bars, and both played well below 2.1 alone (−9% to −14% on held-out deals). A 2.1 member fine-tuned on the same labels was +5.49% on held-out deals, −3.4% on the HIF core and −0.91% as FanBudget's proposer. There is no case for a 20M network trained from scratch; no weights are published.

**2026-12-04 · FanBudget's constant tuning.** [Paired local games](gkbench-fanbudget-tuning-20261203/README.md) chose `low-seq-z2+ord-32` on 2,560 E2 deals. The setting uses the sequential low-budget rule and doubles the ordinary and rich world counts and the bank income. One confirmation on untouched deals gave **+2.50% [+1.01, +4.09]** over stock FanBudget on 4,185 new seeds of the tuning questions, which meets the preset bar for shipping. On 774 HIF-core deals the gain was +3.34% [+0.98, +5.81] with each deal counted equally; with families counted equally the interval, [−0.09, +7.07], includes zero. With UINet 2.2 as proposer the tuned constants gained +3.78% over the control with 2.1 and +1.25% over the tuned constants with 2.1. The setting costs about 1.74 × the control's CPU a decision. No hosted evaluation was created. The S1 rows are in `raw-evidence.tar.gz` and the rest in `evidence.tar.gz`.

**2026-12-04 · The frontier after the tuning.** [Changes to the algorithm itself](gkbench-fanbudget-tuning-20261203/README.md) on top of `low-seq-z2+ord-32`:
- **The race.** A third candidate move, raced under a prior from the proposer, gained +4.88% [+3.25, +6.57] over the tuned setting on C1's 4,185 deals at 1.05 × its CPU (A), or +3.59% at 0.67 × (B). The gain did not appear on the HIF core's held-out families (C2, 774 deals): A +0.47%, B −0.44%.
- **The reconciling step.** Dropping it halves the CPU and costs 1.2 to 2.6% in the races. N3, the one confirmatory arm, scored +3.63% on C1 at 0.47 × and −2.18% [−5.49, +1.23] on C2, below its bar.
- **C2's verdicts.** Every one is inconclusive.
- **The candidate left by both sets.** S2, B's race with reuse and an early stop, scored +2.16% [+0.49, +3.96] on C1 at 0.46 × and +0.45% [−2.95, +4.09] on C2. It needs a confirmation on new seeds.
- **Not done, and where the rows are.** No hosted evaluation was created. The arms' rows are in `frontier-evidence.tar.gz`.

The restoration example above exports a trusted commit into a fresh temporary directory, places the baseline beside the study directories, and expands each evidence archive inside its own study using Python 3.12+. Reading results needs no inference. Re-running a study requires the sibling December 1 experiments it imports, the pinned GKBench SDK, rules-67 engine, master data and native library, plus the appropriate model weights where used. No benchmark is launched by the example.
