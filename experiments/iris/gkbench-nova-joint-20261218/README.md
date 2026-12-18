# Nova Joint · 首步与条件续行联合搜索

在 HIF 核心的 11 道 Anomaly 全力题上，每题用 32 个新自然牌序比较原版 Iris 和联合搜索。两版使用相同的题目、牌序和每步 10 秒限时。全部 704 局通过裁判复播。结果来自离线练习，没有提交 GKBench。

| 版本 / Policy | 几何分 / Geometric mean | 平均分 / Mean | CPU 秒/局 / CPU s per game | 超时 / Over 10 s |
|---|---:|---:|---:|---:|
| Starmine-X Iris | 441,761 | 1,046,115 | 22.99 | 0 |
| Nova Joint | 442,623 | 1,044,739 | 26.09 | 0 |

**保留 Iris。** 几何分变化 +0.20%，题内配对重抽的 95% 区间为 [−0.61%, +1.03%]。联合搜索多用了 13.48% 的进程 CPU。两版在 214 对中全程同招，有 3 对在联合模块启用之前就因内部计时发生分歧。剔除后几何分变化为 +0.33%。

[完整报告](RESULTS.zh.md) · [逐题成绩](questions.csv) · [逐局成绩](deals.csv) · [搜索记录](decisions.csv) · [公开手牌](hands.csv) · [交互报告](Nova-Joint.html)（下载后在本地打开）

## 怎样比较

剩 6、5、4 回合时，[联合搜索](joint.py) 同时评估首步与六种条件续行，在新增手牌或回合变化后按公开状态调整。用 8 个世界提名，再用独立的 8 个世界复核，最后三回合交还 Iris 的 wl2。[冻结方案](PLAN.zh.md) 给出候选、预算和后备动作规则。

这里比较整套方法。快速模拟使用网络贪心续打，实打中每步仍会调用 Iris。建树时与同首步的无计划方案平分，也可能选中带计划的动作。要衡量单独执行计划能带来多少收益，仍需固定首步再做对照。

## Reproduction

On 352 paired HIF Core Full Power practice deals, the joint search changed geometric mean score by +0.20% (95% paired interval −0.61% to +1.03%) at +13.48% process CPU. Iris remains the reference. Scores are raw terminal scores. The interval covers new deals on these eleven fixed questions. No hosted run was created.

Run the offline check from the repository root with Python 3.12 and NumPy. It rebuilds the summary and checks the recorded tables in a temporary directory. The optional Node.js check recomputes scores independently and exercises the interactive report.

```sh
python3 -B experiments/iris/gkbench-nova-joint-20261218/verify.py
node experiments/iris/gkbench-nova-joint-20261218/verify.mjs
```

[games.jsonl](games.jsonl) contains one record per practice game, ordered by pair index and then Iris before Joint. The position field gives actual execution order. Times are relative to the first start. The joint trace records the underlying Iris action on the current public screen, which may differ from the move reached in the separate baseline game. The published records omit workstation identifiers, private logs, wall-clock timestamps and unrelated simulation telemetry.

The [original manifest](sealed.sha256) identifies the experiment before publication. The frozen joint policy, plan, deal panel and order retain their original hashes. The public [Iris adapter](player.py) selects the original 1-SE path directly, without loading unrelated sweeps. The [paired runner](paired.py) has been adapted to omit machine checks and use a separate output directory. Its new runs do not overwrite the archive. The original manifest includes local scripts that differ or are absent here.

To run new games, supply the [Iris runtime dependencies](../README.md), including the original external models, question files and v67 engine. The runner expects one pinned CPU per process and a 5090. With a working v67 SDK and PRL_QUESTIONS pointing to the matching loadouts, [audit_replay.py](audit_replay.py) separately verifies all terminal scores and the public hand transitions. Neither the SDK nor model weights are needed for the offline summary.
