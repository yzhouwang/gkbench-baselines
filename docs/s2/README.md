# S2 成对竞选与续行复用 / S2 Paired Racing and Plan Reuse

GKBench 入口为 `algorithms/ghl_s2.py:S2`，默认使用一个搜索线程。UINet 2.2 从公开观测提名最多三个动作。S2 在共同采样的牌序中分批比较这些动作，并在下一次看到预期公开局面时复用得到足够支持的续行。原生内核保存紧凑的前缀检查点，增量更新触发器索引。无限时运行还可提前区分公开局面不同的模拟世界。

The GKBench entry is `algorithms/ghl_s2.py:S2`, with one search thread by default. UINet 2.2 proposes up to three moves from the public observation. S2 compares them on shared simulated deals and reuses supported continuations when the public screen matches. Compact prefix checkpoints and incremental trigger lookup accelerate the native search. Untimed runs also use early public-screen partitioning.

## 安装与本地试跑 / Install and play locally

使用 Python 3.12、Git、C++17 编译器，以及有权访问的 GKMSProject rules-67 检出。单个推理模型随仓库提供。在仓库根目录运行以下命令，将第一行路径换成本机的 GKMSProject。 / Use Python 3.12, Git, a C++17 compiler and an authorized GKMSProject checkout at the revision below. The inference model is included. Run from the repository root and set the engine path for your machine.

```sh
export GKMS_ROOT=/absolute/path/to/GKMSProject
# GKMSProject a9ba6865266b7bb525775c5f0d3866536c27b91a
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-s2.txt
python tools/prepare_s2_model.py --gkms-root "$GKMS_ROOT"
case "$(uname -s)" in Darwin) ext=dylib ;; Linux) ext=so ;; esac
export GKMSCLIGPU_LIB="$PWD/.deps/libgkmscore-s2.$ext"
export UINET_NATIVE_LIB="$GKMSCLIGPU_LIB"
python runtime/s2_native/build.py --engine "$GKMS_ROOT" --output "$GKMSCLIGPU_LIB"
python examples/local_exam.py "$GKMS_ROOT/GakumasCLI/tests/data/hif59_ano_final_loadout.json" \
  algorithms/ghl_s2.py:S2 --seed 123 --budget 0
```

模型说明、许可及校验见[模型卡](../../runtime/s2_model/README.md)。可选的 LLVM PGO 构建见[内核说明](../../runtime/s2_native/README.md)。 / See the [model card](../../runtime/s2_model/README.md) for provenance and verification, and the [native build guide](../../runtime/s2_native/README.md) for optional LLVM PGO.

## 配对耗时 / Paired timings

在 Mac 的单线程、无限时本地练习中，完整优化版相对前一版 S2 每局 CPU 从 7.565 秒降至 6.952 秒，节省 8.10%（配对 95% 区间 6.87% 至 8.81%）。两版使用同一 UINet 2.2、搜索预算和 18 个开局。466 步动作及全部终分相同。耗时实验使用了 PGO 构建。

In a single-threaded, untimed Mac practice comparison with PGO, mean game CPU fell from 7.565 to 6.952 seconds versus the preceding S2 implementation. All 18 openings ran faster. Both versions used the same model and search budget and matched on all 466 moves and every final score. [逐局结果 / Per-game measurements](practice-timings.csv)
