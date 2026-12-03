# UINet 2.2：重训 FanBudget 的候选网络，以及网络规模先导

UINet 2.2 保持 2.1 的结构（三个 S 规模成员 G3a、G3b、G2，float16 集成，单一温度），只换训练标签。

- **标签来源：** FanBudget(2.1) 在训练题族新牌序上的自身对局。每个非强制决策的一半按哈希抽中，每个合法动作在 SDK
  自带采样器的 16 个世界中走完。后续由 G3a 贪心续行，标签不看真实牌序。
- **训练：** 三个成员各自从 2.1 的权重微调，使用集成门控目标。
- **记录：** 设计、种子、通过线和读法在训练前固定（[计划](PLAN.md)）。全部操作见[运行记录](RUNS.md)，结论见[报告](REPORT.md)。

| 比较（留出题族，题族等权几何比） | 结果 [95%] | 预设通过线 |
|---|---|---|
| E2：FanBudget(2.2) 对 FanBudget(2.1)，5,120 对牌序 | **+1.49%** [+0.45, +2.51] | 点估计 ≥ +1.0%，下界 > 0：通过 |
| E3：2.2 单独贪心 对 2.1 单独贪心 | +6.09% [+3.48, +9.07] | 下界 > −3.0%：通过 |
| FanBudget 决策 CPU / 中位推理延迟（2 线程） | ×1.002 / ×1.038 | ≤ ×1.05 / ≤ ×1.10：通过 |

五条通过线全部达到，按计划读作“可替换”。

之后在本地对 HIF 核心的 120 题各打 4 副练习牌序：480 局，89 个题族均未参与训练，见 [HIF 核心本地轮](HIFCORE.md)。

| HIF 核心本地轮 | 结果 [95%] |
|---|---|
| 2.2 单独 对 2.1 单独 | −0.74% [−4.70, +3.45] |
| FanBudget(2.2) 对 FanBudget(2.1) | +0.71% [−2.20, +3.65] |

- FanBudget 的搜索在任一网络之上增加 14–15%。
- 按 12-02 网站比值折算：单网络 0.438 → 0.435，FanBudget 0.516 → 0.520。
- **在 HIF 核心上看不出可测的提升。** 发布版 FanBudget 仍使用 2.1；未创建或提交任何网站评测。

结果复核：Astra 额度用尽期间，由 Fable 5.2 high 只读复核（[记录](reviews/results-review-fable.md)），所有 E2/E3 数字复现，结论不变。

## 规模先导：约 20M 参数的网络是否更好

用户问能否换成约 20M 参数的更大 transformer。设计在任何对局成绩之前固定（[设计](PILOT.md)，[结果](PILOT_REPORT.md)）。

- **标签：** FanBudget(2.1) 在训练题族新牌序上自己选的动作（复制标签）。共 316,375 个训练决策，每个决策约 0.87 CPU 秒，约为上面公平标签的 1/20。
- **训练的网络：**
  - S（5.35M，与 2.1 的成员同规模）和 M（27.4M），均从零训练；全量数据各两个种子，另有 25% 和 50% 数据量；
  - S21：以 2.1 的成员 G3a 为起点微调的 S。
- **选择：** 只按验证集上与 FanBudget 的一致率，不看对局成绩。

| 比较 | 结果 [95%] | 读法 |
|---|---|---|
| P1：M 对 S，单独贪心，E2 的 2,560 副牌序（两个种子的几何平均） | +4.42% [−0.13, +10.61] | 预设线下为“不确定”。偏正：HIF 核心 +2.81%；去掉 7 副 S 得 0 分的牌序后 +2.65% [−0.60, +6.39] |
| 从零训练的 S、M 对 2.1 单独 | E2 −9% 至 −14%；HIF 核心 −27% 至 −31% | 不具竞争力；M 的延迟为 2.1 的 1.28 倍 |
| S21 对 2.1 单独：E2 / HIF 核心 | +5.49% [+2.58, +8.67] / −3.4% [−7.0, +0.2] | E2 上与 2.2 单独不可分（−0.81% [−3.00, +1.37]）；不含 idolroad 为 +2.20% |
| P4：FanBudget(S21) 对 FanBudget(2.1)，1,280 副 | −0.91% [−3.22, +1.21] | 不是更好的候选网络；未测试 M 作候选网络 |
| P5：中位延迟对 2.1 集成 | S 约 ×0.36–0.39，M ×1.28 | |

- **结论：** 不建议从零训练 27M 网络。
  - 规模效应约 +3% 至 +4%，仍未确定，且远小于从 2.1 起步带来的差距（约 15–20 个百分点）。
  - 若有 2.1 式的预训练或多得多的标签，更大的网络是否有用，本先导无法判断。
- **复核：** 由 Fable 5.2 high 只读复核（[记录](reviews/pilot-review-fable.md)）。无 P0，所有数字复现；报告据其意见修订。
- **权重：** 未发布。

## 本目录与证据

- **快照来源：** 研究仓库的提交 `bacd375`，原目录名 `uinet22-20261203`；它取代先前基于 `30055d2` 的快照。
- **替换为尖括号占位符或改写的内容：**
  - 机器路径、工作站地址和密钥名（如 `<workspace>`、`<rules-67 GKMS_ROOT>`、`<workstation>`）；
  - 团队私有仓库的名称及其固定提交；
  - 工作站上另一 GPU 服务的名称和控制命令。
- **对话原话：** 文中引用的用户对话原话改写为转述。
- **说明：** 脚本用于追溯，不能原样运行。
- **未收录：**
  - 起始笔记，以及另一个智能体会话的记录（`RECORD.md`）；
  - 对照团队内部文档的论断核查（`CLAIMS.md`、`claims/`）；
  - 评审用的脱敏脚本 `reviews/make_bundle.py`。
  - 文中对这些文件的引用保留原样。
- **权重和训练标签均未收录。** 2.2 的 ONNX（SHA-256 `935c7bae…`）和先导的网络只在本地保存，完整哈希见 `results/` 和 [先导结果](PILOT_REPORT.md)。
- **[证据压缩包](evidence.tar.gz)** 按原 `out/` 布局保存合并后的逐局成绩：
  - E2 的 5,120 局（`out/e2-final/`，含逐局 CSV、统计与判定）；
  - HIF 核心本地轮的 480 局（`out/hifcore-final/`）；
  - 先导的 G、H、F 三组对局（`out/pilot-final/`）。
- **重算：** 在本目录运行 `tar -xzf evidence.tar.gz` 展开。`eval/stats.py`、`eval/hifcore_stats.py` 和 `eval/pilot_stats.py` 从这些文件重算上面的表。先导的逐局 CSV 也在 `results/pilot/`。

## English

UINet 2.2 keeps 2.1's architecture (three size-S members, a float16 ensemble, one temperature) and changes only the
labels.

- **Labels:** fair 16-world rollouts (G3a continuation, no foresight) of every legal move, at half of
  FanBudget(2.1)'s non-forced decisions on fresh deals of training families.
- **Training:** each member is fine-tuned from 2.1 with the ensemble-gate target.
- **Record:** bars, seeds and readings were fixed before training ([plan](PLAN.md), [runs](RUNS.md), [report](REPORT.md)).

On held-out families it passed all five bars:

| comparison | result [95%] |
|---|---|
| FanBudget(2.2) vs FanBudget(2.1), 5,120 paired deals | +1.49% [+0.45, +2.51] |
| 2.2 alone vs 2.1 alone | +6.09% [+3.48, +9.07] |
| CPU / latency | ×1.002 / ×1.038 |

A later local round on the HIF core found no measurable upgrade. It used 120 questions × 4 practice deals, from
families never trained on ([HIFCORE.md](HIFCORE.md)).

| HIF core round | result [95%] |
|---|---|
| 2.2 alone vs 2.1 alone | −0.74% [−4.70, +3.45] |
| FanBudget(2.2) vs FanBudget(2.1) | +0.71% [−2.20, +3.65] |

Search adds 14–15% over either network. The released FanBudget keeps 2.1, and nothing was submitted to the site.
Fable 5.2 high reviewed the results read-only and reproduced every E2/E3 number.

**Size pilot.** The question was whether a ~20M transformer would help. The design was fixed before any game score
([design](PILOT.md), [results](PILOT_REPORT.md)).

- **Labels:** copy labels, FanBudget(2.1)'s own moves: 316,375 training decisions at 0.87 CPU-s each, about 1/20 of
  the cost of fair labels.
- **Networks trained:**
  - S (5.35M) and M (27.4M) from scratch, two seeds at full data, plus 25% and 50% data fractions;
  - S21, a 2.1 member fine-tuned on the same labels.
- **Results:**

  | comparison | result [95%] | reading |
  |---|---|---|
  | M vs S as greedy players (P1) | +4.42% [−0.13, +10.61] | inconclusive under the fixed bars |
  | the same, on the HIF core | +2.81% | |
  | the same, without the 7 deals where a scratch S scored 0 | +2.65% [−0.60, +6.39] | |
  | scratch S and M vs 2.1 alone | −9% to −14% on E2, −27% to −31% on the HIF core | not competitive |
  | S21 vs 2.1 alone, E2 / HIF core | +5.49% [+2.58, +8.67] / −3.4% [−7.0, +0.2] | +2.20% on E2 without idolroad |
  | S21 vs 2.2 alone, E2 | not separated | |
  | FanBudget(S21) vs FanBudget(2.1) | −0.91% [−3.22, +1.21] | no proposer upgrade |
  | latency vs 2.1's ensemble | S ×0.36–0.39, M ×1.28 | |

- **Conclusion:** there is no case for a 27M network trained from scratch on these labels. The size effect, about
  +3% to +4%, is unresolved and small next to the effect of starting from 2.1. A larger network with 2.1-like
  pretraining or far more labels was not tested.
- **Review:** Fable 5.2 high reviewed it read-only ([record](reviews/pilot-review-fable.md)): no P0, every number
  reproduced. The report was revised on its findings.
- **Weights:** not published.

**This folder.** This is a redacted snapshot of research commit `bacd375`, replacing the earlier snapshot of
`30055d2`.

- **Placeholders:** machine paths, addresses and key names; the group's private repository name and its pinned
  commit; the name and commands of another GPU service on the workstation. All are angle-bracket placeholders.
- **Paraphrased:** the user's chat messages are paraphrased, never quoted.
- **Scripts** document what ran; they do not run as is.
- **Not included:**
  - the starting note and another agent session's record (`RECORD.md`);
  - the claims check against the group's internal documents;
  - the review redactor;
  - weights and training labels.
- **Evidence:** `evidence.tar.gz` holds the merged per-deal score ledgers in the original `out/` layout: E2, the HIF
  core round, and the pilot's G, H and F runs. Extract it here to recompute the tables with `eval/stats.py`,
  `eval/hifcore_stats.py` and `eval/pilot_stats.py`. The pilot's per-deal CSVs are also in `results/pilot/`.
