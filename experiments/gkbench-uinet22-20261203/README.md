# UINet 2.2：重训 FanBudget 的候选网络

UINet 2.2 保持 2.1 的结构（三个 S 规模成员 G3a、G3b、G2，float16 集成，单一温度），只换训练标签。标签取自 FanBudget(2.1) 在训练题族新牌序上的自身对局。每个非强制决策的一半按哈希抽中，每个合法动作在 SDK 自带采样器的 16 个世界中走完。后续由 G3a 贪心续行，标签不看真实牌序。三个成员各自从 2.1 的权重微调，使用集成门控目标。设计、种子、通过线和读法在训练前固定（[计划](PLAN.md)），全部操作见[运行记录](RUNS.md)，结论见[报告](REPORT.md)。

| 比较（留出题族，题族等权几何比） | 结果 [95%] | 预设通过线 |
|---|---|---|
| E2：FanBudget(2.2) 对 FanBudget(2.1)，5,120 对牌序 | **+1.49%** [+0.45, +2.51] | 点估计 ≥ +1.0%，下界 > 0：通过 |
| E3：2.2 单独贪心 对 2.1 单独贪心 | +6.09% [+3.48, +9.07] | 下界 > −3.0%：通过 |
| FanBudget 决策 CPU / 中位推理延迟（2 线程） | ×1.002 / ×1.038 | ≤ ×1.05 / ≤ ×1.10：通过 |

五条通过线全部达到，按计划读作“可替换”。之后在本地对 HIF 核心的 120 题各打 4 副练习牌序（480 局，89 个题族均未参与训练，见 [HIF 核心本地轮](HIFCORE.md)）。2.2 单独较 2.1 −0.74% [−4.70, +3.45]；放进 FanBudget 较原版 +0.71% [−2.20, +3.65]；FanBudget 的搜索在任一网络之上增加 14–15%。按 12-02 网站比值折算，单网络 0.438 → 0.435，FanBudget 0.516 → 0.520。**在 HIF 核心上看不出可测的提升。** 发布版 FanBudget 仍使用 2.1；未创建或提交任何网站评测。

结果复核：Astra 额度用尽期间，由 Fable 5.2 high 只读复核（[记录](reviews/results-review-fable.md)），所有 E2/E3 数字复现，结论不变。

## 本目录与证据

- 快照来自研究仓库的提交 `30055d2`，原目录名 `uinet22-20261203`。机器路径、工作站地址和密钥名替换为尖括号占位符（如 `<workspace>`、`<rules-67 GKMS_ROOT>`、`<workstation>`），脚本用于追溯，不能原样运行。
- 未收录：起始笔记、对照团队内部文档的论断核查（`CLAIMS.md`、`claims/`）、评审用的脱敏脚本 `reviews/make_bundle.py`。文中对这些文件的引用保留原样。
- 未收录权重和训练标签。2.2 的 ONNX（SHA-256 `935c7bae…`，完整值见 `results/`）只在本地保存；发布与否由作者决定。
- [证据压缩包](evidence.tar.gz) 按原 `out/` 布局保存合并后的逐局成绩：E2 的 5,120 局（`out/e2-final/`，含逐局 CSV、统计与判定）和 HIF 核心本地轮的 480 局（`out/hifcore-final/`）。在本目录运行 `tar -xzf evidence.tar.gz` 展开。`eval/stats.py`、`eval/hifcore_stats.py` 从这些文件重算上表。

## English

UINet 2.2 keeps 2.1's architecture (three size-S members, a float16 ensemble, one temperature) and changes only the labels: fair 16-world rollouts (G3a continuation, no foresight) of every legal move at half of FanBudget(2.1)'s non-forced decisions on fresh deals of training families, fine-tuning each member from 2.1 with the ensemble-gate target. Bars, seeds and readings were fixed before training ([plan](PLAN.md), [runs](RUNS.md), [report](REPORT.md)).

On held-out families it passed all five bars: FanBudget(2.2) vs FanBudget(2.1) +1.49% [+0.45, +2.51] on 5,120 paired deals; 2.2 alone vs 2.1 alone +6.09% [+3.48, +9.07]; CPU ×1.002; latency ×1.038. A later local round on the HIF core (120 questions × 4 practice deals, families never trained on; [HIFCORE.md](HIFCORE.md)) found no measurable upgrade: −0.74% [−4.70, +3.45] alone and +0.71% [−2.20, +3.65] inside FanBudget, with search adding 14–15% over either network. The released FanBudget keeps 2.1, and nothing was submitted to the site. The results were reviewed read-only by Fable 5.2 high, which reproduced every E2/E3 number.

This is a redacted snapshot of research commit `30055d2`. Machine paths, addresses and key names are angle-bracket placeholders, so the scripts document what ran rather than run as is. The starting note, the claims check against the group's internal documents and the review redactor are not included, and neither are weights or training labels. `evidence.tar.gz` holds the merged per-deal score ledgers (E2 and the HIF core round) in the original `out/` layout; extract it here to recompute the tables with `eval/stats.py` and `eval/hifcore_stats.py`.
