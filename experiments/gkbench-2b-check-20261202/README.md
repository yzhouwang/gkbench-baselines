# 工作站 Qwen 2B 对照

三个检查点各完成初和 HIF 各一局，随即按要求停止。六条正式终局记录的分数与使用的模型、提示、题目、种子一一对应。三条 NIA 轨迹在终局前中断，另外 21 个预选位置在服务关闭时还没有执行动作。HIF 检验使用初培育数据训练的模型跨赛制迁移的表现。[终分](completed-scores.csv) · [实验结果](RESULTS.md) · [预选清单](fullgames/selection.json)

从这个目录运行 `python3 check_archive.py` 即可用 Python 标准库对照逐局终分、四条基准记录、推理设备和代码哈希。该命令只读文件。原始裁判和适配器检查使用下列工作区结构。

| 目录 | 内容 |
|---|---|
| `fullgames/alltypes-*` | 最终提示格式的 30 个模型与牌序组合，包括六条完整轨迹和停止记录 |
| `reference` | 同开局 UINet 与 FanBudget 的原始记录，复制时核过上一轮裁判重放清单的 SHA-256 |
| `fullgames/attempts`、`fullgames/original-format-timing` | 重试前的超时记录，以及旧提示格式的一次预热对局 |
| `opening` | 10 个开局的首步对照，以 UINet 续行得到的 576 个终分 |
| `menu`、`tail` | 候选对照代码、抽牌后续试验设计与公共输入检查。停止时完成的 2B 抽牌续行为零 |
| `runtime` | 工作站、权重身份以及 CPU 内核和串行调度脚本 |

### 原脚本的工作区

脚本保留了推理时的原始字节。完整工作区还包括 `gkbench-submission-20261115` 中的旧适配器、`gkbench-p3-full-20261201` 的题目和裁判设置、`gkbench-context-draw-20261202` 的原始实验数据，以及 `third_party` 中配置好的 UINet 环境。模型文件和本机 rules 67 SDK 单独提供。已有这套环境时，可以将本归档复制到临时目录，再链接原工作区的依赖，在副本里运行 `summarize.py` 重建进度表。两行完整同场对照见 `completed-scores.csv`。

```sh
# 从本归档目录执行，workspace 指向原实验工作区。
workspace=/path/to/original/workspace
scratch=$(mktemp -d)
cp -R . "$scratch/gkbench-2b-check-20261202"
for name in gkbench-submission-20261115 gkbench-p3-full-20261201 gkbench-context-draw-20261202 third_party; do
  ln -s "$workspace/$name" "$scratch/$name"
done
python3 "$scratch/gkbench-2b-check-20261202/summarize.py"
```

## English

Three Qwen 2B checkpoints each finished the same Hajime and HIF opening before the run was stopped. The archive includes the six completed traces, four matched baseline traces, the frozen selection, and the interrupted runs. Run `python3 check_archive.py` to check the completed score table. The historical scripts expect the surrounding experiment and engine directories shown above. No 2B draw-continuation rollout was completed.
