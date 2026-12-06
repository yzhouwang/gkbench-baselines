# FanBudget Pro（UINet 2.2）

官网入口是 `algorithms/ghl_fan_budget_pro.py:FanBudgetPro`。UINet 2.2 从公开画面提名根动作，S2 在共同抽样的模拟牌序上分批比较动作，并可复用多个世界都支持的公开续行。对每个需要求解的模拟世界，调用 GNRPA `policy_search`，状态转移预算为 10,000，`stabilization=3`，种子为 `182 + world`。各次搜索独立初始化。每步十秒的时限覆盖整个决策，包括它触发的多次求解。[生产调用](../../runtime/s2/core.py)

`known-deck-kernel` 实验另有跨世界传递策略、修复路线的求解器。它在没有前一个世界的策略可用时用 10k，后续搜索可配成 10k 或 4k。

The public entry uses UINet 2.2 for root nominations, paired simulated deals for action selection and shared public continuations for plan reuse. Each continuation search starts independently and gets a budget of 10,000 native transitions with stabilization 3. The ten-second deadline applies to the entire decision. The separate known-deck research kernel couples searches across worlds through a donor policy and route repair. Its first search uses 10k and subsequent searches can use 10k or 4k.

## 构建与本地运行 / Build and play locally

按 [S2 安装说明](README.md) 准备固定版本的 SDK、rules 67 引擎和 UINet 2.2。在仓库根目录运行下面的命令。`--combined` 构建区域变更跟踪、双倍检查点池、工作区复用和其他原生优化。官方工作站还在本机采集了 GCC PGO 数据。 / Follow the S2 setup instructions, then run these commands from the repository root. The hosted workstation used the combined native build with a profile collected on the same machine. [PGO 构建方法 / PGO build instructions](../../runtime/s2_native/README.md)

```sh
case "$(uname -s)" in Darwin) ext=dylib; cxx=clang++ ;; Linux) ext=so; cxx=g++ ;; esac
export GKMSCLIGPU_LIB="$PWD/.deps/libgkmscore-pro.$ext"
export UINET_NATIVE_LIB="$GKMSCLIGPU_LIB"
python runtime/s2_native/build.py --combined --cxx "$cxx" --engine "$GKMS_ROOT" --output "$GKMSCLIGPU_LIB"
python examples/local_exam.py "$GKMS_ROOT/GakumasCLI/tests/data/hif59_ano_final_loadout.json" \
  algorithms/ghl_fan_budget_pro.py:FanBudgetPro --seed 123 --budget 10
```

## HIF 官方同牌序复测 / Paired hosted HIF run

两次托管运行使用同一榜单条目、120 道 HIF 核心题各 8 个固定保密牌序。两次均为一个搜索线程，每步 10 秒。用本仓库的构建脚本在同一台 i9-14900KF 上重新采集 GCC 13.3 的 PGO 数据，重编译的原生库与官网运行实际加载的库逐字节相同。SHA-256 为 `18fdb5a9775ac785a4ede1a56fff9903c699e8bc4902e082348915dbc96be1f1`。

Both hosted runs used one thread, ten seconds per decision and the same eight private deals for each of the 120 HIF core questions. Rebuilding on the i9-14900KF with GCC 13.3 and a freshly collected profile reproduced the exact shared library loaded by the hosted worker.

| 运行 / Run | 相对上限 / Oracle ratio ± SE | 平均分 / Mean | 单步 P50 / P95 | 秒/局 / Think s per game | 超时 / 错误 |
|---|---:|---:|---:|---:|---:|
| [上一轮 / Earlier](https://gakumas.wiki/runs/template-hif-ghl-fan-budget-pro-yzhouwang-67680bee354b) | 54.11% ± 0.68 pp | 753,989 | 361 ms / 1.60 s | 17.46 | 0 / 0 |
| [本轮 / Combined + PGO](https://gakumas.wiki/runs/template-hif-ghl-fan-budget-pro-yzhouwang-5d12d9351cc5) | 54.11% ± 0.68 pp | 753,989 | 242 ms / 1.07 s | 12.03 | 0 / 0 |

960 局的出牌序列及终分逐局一致，累计思考时间节省 31.09%。其中 22 局经 Mac 转发请求，938 局由工作站直连官网。在这 938 个相同格子上，每局由 17.47 秒降为 11.62 秒，节省 33.49%。官网计时包含通信开销。 / All 960 public action sequences and final scores matched. Total hosted thinking time fell by 31.09%. A Mac relayed the first 22 games. On the remaining 938 matched deals, which the workstation played through a direct connection, mean thinking time fell by 33.49%. Hosted timings include communication. [逐局记录 / Paired results](hif-pro-hosted.csv)

## 双线程本地测速 / Two-thread local benchmark

五个集合和 HIF 核心各选 4 个题族，每族 1 个练习牌序。每步限时 10 秒，同一机器一次运行一局，四个版本轮换。下表基线是已启用限时公开分组、区域变更跟踪和双倍检查点池的前一版 S2。 / Each host ran the same 24 deals across six panels, with two search threads and a ten-second decision deadline. Arms alternated, with one game active at a time. The comparison baseline already included timed public grouping, zone tracking and the larger checkpoint pool.

| 机器 / Host | 合并版＋PGO 的整局 CPU 节省 / Game CPU saving | 实际耗时节省 / Wall-time saving | 逐步出牌及终分相同 / Matching games |
|---|---:|---:|---:|
| Linux · i9-14900KF | 17.19% | 18.71% | 24/24 |
| macOS · M3 Max | 14.26% | 13.14% | 24/24 |

新版和基线都启用 PGO 时，Linux 工作站仍省 13.64% CPU 和 14.90% 实际时间。 / With PGO on both Linux builds, the combined implementation saved 13.64% game CPU and 14.90% wall time. [四个版本逐局计时 / Per-game timings for all four arms](pro-practice-pgo.csv)
