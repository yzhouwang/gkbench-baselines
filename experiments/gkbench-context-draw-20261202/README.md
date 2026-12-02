# 公开局面抽牌估值与 UINet 对照

[实验结论](RESULTS.md)汇总五个集合上 186 副共同牌序的终分与实耗 CPU。[逐局成绩](four-policies.csv)保留题目、题族、集合、牌序和四种打法的终分。替换网络 G3a 的[逐局成绩](network_swap/scores.csv)单列。

本目录保存冻结的[模型权重](model/context-model.json.gz)、[推理入口](model/context_policy.py)、实验设计、运行与复核脚本、逐局分数、统计结果和原版裁判回放校验清单。冻结脚本按原有工作区布局寻找引擎、模型及前序实验，实验记录中的 SHA-256 对应这些脚本的原始字节。

## 在研究工作区复核

原始工作区包含同名实验目录和相邻的早期 GKBench 实验。[原始记录压缩包](raw-evidence.tar.gz)包含 2,010 份逐步回放与状态快照，展开后共 13,800,768 字节。新工作区可先把本目录复制到与旧实验并列的位置，再在复制后的目录中运行 `tar -xzf raw-evidence.tar.gz`。[数据清单](raw-evidence.json)给出每个子目录的数量、字节数和 SHA-256。多数脚本还使用该工作区的 rules 67 SDK、原生库、UINet 权重或前一轮训练样本。具体版本见[冻结清单](bench/context-freeze.json)。

在当前 Git 目录运行以下命令，可定位同级研究工作区，核对其中的脚本、模型和原始记录，然后用原版裁判复核公开局面卡价的 186 局。工作区位于别处时，把环境变量 `GKBENCH_WORKSPACE` 设为包含原始同名实验目录的父目录。

```bash
archive=$(python3 workspace.py) && cd "$archive" && bash bench/env.sh verify.py context
```

## English

The snapshot includes the trained draw-value model, frozen research code, paired scores, replay verification ledgers and analysis. The commands above use the original workspace layout, verify source and raw-artifact hashes, and locate the rules-67 referee used for the context arm. The reports and score tables can be read directly from Git.
