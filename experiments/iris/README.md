# Starmine-X Iris

[算法全景海报 · A0 PDF](gkbench-starmine-x-iris-20261216/infographic/Starmine-X-Iris-Atlas-A0.pdf) · [高清 PNG](gkbench-starmine-x-iris-20261216/infographic/Starmine-X-Iris-Atlas.png) · [线性门控拆解](gkbench-starmine-x-iris-20261216/infographic/Starmine-X-Iris-Method.png) · [中文成绩海报](gkbench-starmine-x-iris-20261216/infographic/Starmine-X-Iris-ZH.pdf) · [Results in English](gkbench-starmine-x-iris-20261216/infographic/Starmine-X-Iris-EN.pdf)

网络把某个动作排在第一位，模拟却给了另一个动作更高的分。Iris 怎样决定是否改选？海报沿一局 40 步的 Sense 练习轨迹解释这个问题。第 17 步和第 18 步的模拟都支持改选，线性门控只批准了后一次。海报中的教学算例与真实轨迹分别标示。

[![算法拆解预览](gkbench-starmine-x-iris-20261216/infographic/Starmine-X-Iris-Atlas-preview.png)](gkbench-starmine-x-iris-20261216/infographic/Starmine-X-Iris-Atlas-A0.pdf)

## 运行路径 / Decision path

1. [专家混合](gkbench-hif-mix-routed-20261214/worker.py) 按公开类型等权插值前中期网络参数。Sense 用 aug 和 SSP，Logic 用 aug 和 LSP，Anomaly 用两版 ASP。
2. [Cross](gkbench-asp-race-fast-20261212/vendor/rls/cross.py) 在剩余至少 7 回合时按条件比较前两名。剩余 4 至 6 回合时，[GPU Racing](gkbench-racing-batch-20261214/burst.py) 在共享模拟牌序上筛选候选。
3. [线性门控](gkbench-racing-gate-20261214/agent.py) 用 [47 项特征](gkbench-racing-gate-20261214/features.py) 预测采用提案后的对数收益。训练标签来自另外 16 个牌序上的网络贪心续打。预测大于零才改选。
4. [wl2](gkbench-asp-race-fast-20261212/vendor/pmx/policy.py) 接管末三回合，切换到独立 ONNX 先验，逐世界搜索后按公开历史协调续行。

Iris averages expert parameters by idol type. Cross compares early moves. GPU Racing proposes a switch with four to six turns left. A ridge model accepts the proposal only when its predicted gain is positive. The final three turns use a separate prior and search policy. The gate targets greedy continuations on new simulated deals. A positive prediction does not guarantee an improvement in a particular game.

[Nova Joint · 首步与条件续行联合搜索](gkbench-nova-joint-20261218/README.md) 在 HIF 核心全力的 352 对练习局中，几何分变化 +0.20%，CPU 增加 13.48%。保留 Iris。 / On 352 paired Full Power practice deals, the 95% interval for the geometric score change spanned −0.61% to +1.03%. Iris remains the reference.

## GKBench v67 · 2026-12-16

| 集合 / Set | 计分 / Planned | Iris 相对上限 | 对 Prism 的配对几何变化 |
| --- | ---: | ---: | ---: |
| [HIF 核心](gkbench-starmine-x-iris-20261216/official/RESULTS.md) | 960 / 960 | 60.37% | +2.11% |
| [N.I.A](gkbench-starmine-x-iris-sets-20261216/RESULTS.md) | 156 / 156 | 70.30% | +0.95% |
| 初 | 96 / 96 | 86.39% | −1.17% |
| 偶像之路 | 160 / 161 | 71.49% | +2.44% |

[HIF 逐局对照](gkbench-starmine-x-iris-20261216/official/paired.csv) · [其他三组逐局对照](gkbench-starmine-x-iris-sets-20261216/paired.csv) · [HIF 独立练习](gkbench-starmine-x-iris-20261216/RESULTS.md) · [八个官网记录与完整数值](gkbench-starmine-x-iris-20261216/infographic/source/benchmark.json)

HIF 有一步超时，该局已计分。偶像之路 AS-DKZPWSS9 在两版均缺项，初有一局 Prism 为零分。两版都得正分的 1,371 对按局等权合并，几何变化为 +1.79%。这是本次分析的统计量，官网按集合分别排名。

The four comparisons use matching questions and deal slots. The pooled geometric change includes 1,371 positive pairs. One Idol Road deal was missing and one Hajime comparison had a zero denominator. The HIF run includes one timed-out step in a scored game. The reports describe the archived snapshot.

## 离线复核 / Offline verification

从仓库根目录运行以下命令。只需要 Python 3.12 和 NumPy，无需账户、GPU、权重或联网。验证器检查 54 个依赖文件，重新拟合 89 个题族中的 1,637 条去重练习提案，并重算海报数据。

Run from the repository root with Python 3.12 and NumPy. This checks the source manifest, refits the gate, runs leave-one-family-out validation and checks the figures against archived scores. It does not start a hosted evaluation.

```sh
python3 -B experiments/iris/verify.py
```

[海报源码及排版说明](gkbench-starmine-x-iris-20261216/infographic/source/README.md) · [门控权重](gkbench-racing-gate-20261214/model.json) · [交叉验证](gkbench-racing-gate-20261214/training.json) · [原始源文件哈希](gkbench-starmine-x-iris-20261216/sources.json)

## 复现范围 / Scope

[HIF 适配器](gkbench-starmine-x-iris-20261216/iris.py) 和 [其他集合的兼容适配器](gkbench-starmine-x-iris-sets-20261216/iris_checked.py) 保留了研究环境的相对路径。练习标签按原顺序合并为一个 JSONL，复核只保留所需的练习轨迹与公共比分。官方保密牌序、会话回执和凭据不在仓库中。

The GPU runner is a research snapshot. Running full games requires the v67 GKBench SDK, the native GKMS engine, upstream game tables, loadouts and the matching external PyTorch and ONNX checkpoints. See the [base model hashes](gkbench-asp-race-fast-20261212/routes.json), [specialists](gkbench-hif-mix-routed-20261214/models.json) and [workstation environment](gkbench-asp-race-fast-20261212/env.sh). The historical launchers assume those resources and paths. The original hostname check now reads IRIS_EXPECTED_HOST. The hosted helpers can publish runs and are outside the offline verification path. Historical report generators require the original session files. The packaged figure checks work from the public score tables alone.

The repository license covers the author's code. The snapshot retains the [upstream license](gkbench-asp-race-fast-20261212/vendor/runtime/s2_model/LICENSE.upstream). External models, engine and game data remain subject to their own terms.
