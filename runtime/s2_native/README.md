# S2 原生搜索加速器 / S2 native search accelerator

## 本机构建和验证

该目录提供 S2 的原生加速代码。构建需要 Python 3、支持 C++17 的 Clang 或 GCC，以及单独取得的 GKMSProject 源码版本 `a9ba6865266b7bb525775c5f0d3866536c27b91a`（rules 67）。构建器校验 18 个引擎源文件，在临时目录应用改动，然后原子替换指定的输出文件。运行本地练习和验证还需要项目根目录的 S2 环境，包含固定版本的 GKBench 和对应的引擎数据。

在仓库根目录运行以下命令。将 `GKMS_ROOT` 设为引擎检出的绝对路径。macOS 使用 `.dylib`，Linux 使用 `.so`。

```sh
export GKMS_ROOT=/absolute/path/to/GKMSProject
libdir="$PWD/.deps/s2-native"
suffix=so
if [ "$(uname -s)" = Darwin ]; then suffix=dylib; fi
lib="$libdir/libgkmscore-s2.$suffix"

python3 runtime/s2_native/build.py --engine "$GKMS_ROOT" --output "$lib"
export GKMSCLIGPU_LIB="$lib" UINET_NATIVE_LIB="$lib"
fixture="$GKMS_ROOT/GakumasCLI/tests/data/hif59_ano_final_loadout.json"
python3 runtime/s2_native/verify.py --library "$lib" "$fixture"
```

验证脚本在同一公开开局的前、中、后段取局面，固定种子和转移预算，输出已完成与拒绝的搜索次数和结果摘要。要逐项比较两个 S2 构建，增加 `--reference /absolute/path/to/other-s2-library`。该模式对比分数、完整动作路线、计数器和剔除时钟读数后的收敛曲线。想与未启用前缀缓存的原引擎比终局得分和路线时，加 `--route-only`。两边都用 `--rng-witness` 构建时，可在验证命令中也加该选项，比对搜索随机数发生器的全部 624 个状态字和当前位置。

**改动范围。** 在适用的单世界、固定转移预算搜索中，每个动作前缀记录可选动作及后继，用按需保存的紧凑检查点恢复模拟。小型终局树可在搜索实际找到已证最优路线后结束。轨迹共享只读特征，策略更新只复制已经使用的权重。引擎按触发器新增或失效情况维护索引。真实时间截止模式和带规则约束的搜索沿用原生逐步模拟。短路终局证明会改变与无缓存引擎的搜索计数。与已发布的同算法构建比较时，仍可逐项核对计数和随机状态。

## Build and validate locally

The commands above build the shared library from a separately supplied rules-67 GKMSProject checkout. The source manifest also accepts a matching source archive. Set both library environment variables before importing GKBench or UINet. The ABI remains the pinned engine's `gk_policy_search` / `gk_policy_search_rules` API. The optional test build additionally exports `gk_copy_search_rng(uint32_t[624], int32_t*)`; invoke it on the thread that just completed a valid search.

`verify.py` accepts one or more practice loadouts and produces a deterministic digest for the same input order, machine ABI, seed and transition budget. With `--reference`, each library receives the same native state, prior table and parameters. Use the default full comparison between S2 builds, or `--route-only` for comparison to a stock engine with different internal search accounting.

On macOS arm64 with Apple Clang 17, the single fixture in the example produced 20 completed searches, zero refusals and digest `6f421c8a94dd74a7db7dd7acd0e243c361dffaf2b93fa790f3606d1285f9ae4c`. The ordinary build, LLVM-instrumented build and locally profile-optimized build agreed.

The accelerator memoizes fixed-world action prefixes, stores packed checkpoints in a bounded arena, and can certify exhausted or very small endgames. It also reuses immutable trace features, copies live policy coordinates and updates the engine's trigger lookup incrementally. The standard compiler settings are `-O3` and `-ffp-contract=off`. The original release was exercised on macOS arm64. The combined build was also validated on x86-64 Linux with GCC 13.3.

### FanBudget Pro 合并版与 Linux GCC PGO / Combined build and Linux GCC PGO

`--combined` 构建本次托管运行使用的原生代码，并按本机 CPU 生成指令。在可验证的固定牌序搜索中保留 GNRPA 的动作、预算与伪随机数序列，同时加入区域跟踪、双倍检查点池、线程工作区复用、热效果专用路径、批量抽牌及采样和合法动作快路。普通构建和所有 PGO 构建均从同一份经 SHA-256 校验的引擎源码开始。

The combined build uses native CPU tuning. Build it on the deployment machine. For a plain combined library, add `--combined` to the initial build command. For GCC PGO, keep the same profile directory, compiler and host across both compilations. Each training run uses its own counter directory. The build rejects missing or mismatched counters.

```sh
# Linux + GCC, from the repository root with the S2 environment active
native=runtime/s2_native
mkdir -p "$libdir"
profile_dir=$(mktemp -d)
base="$libdir/libgkmscore-s2-base.so"
training="$libdir/libgkmscore-pro-train.so"
optimized="$libdir/libgkmscore-pro-pgo.so"
python3 "$native/build.py" --engine "$GKMS_ROOT" --cxx g++ --output "$base"
python3 "$native/build.py" --engine "$GKMS_ROOT" --cxx g++ --combined \
  --gcc-profile-generate "$profile_dir" --output "$training"

# Use a local practice loadout to collect a profile.
python3 "$native/verify.py" --library "$training" --reference "$base" "$fixture"
python3 "$native/build.py" --engine "$GKMS_ROOT" --cxx g++ --combined \
  --gcc-profile-use "$profile_dir" --output "$optimized"
python3 "$native/verify.py" --library "$optimized" --reference "$base" "$fixture"
export GKMSCLIGPU_LIB="$optimized" UINET_NATIVE_LIB="$optimized"
```

正式工作站的 GCC 13.3 训练使用四个公开开发开局。要重放这批查询，在全新的训练目录中，将上面单开局的训练命令替换为下列命令。第三个参数为玩家配牌存档 `AS-XEMW7R9D` 的导出文件，其余三个来自固定引擎的测试数据。验证器接受原始配牌 JSON 和带 `loadout` 字段的 GKBench 存档，按内容校验顺序及摘要。[公开配牌](https://gakumas.wiki/api/saves/AS-XEMW7R9D?answers=0) · [四个训练开局的摘要](profile-loadouts.json)

```sh
data="$GKMS_ROOT/GakumasCLI/tests/data"
python3 "$native/verify.py" --workstation-panel --library "$training" --reference "$base" \
  "$data/hif59_ano_final_loadout.json" "$data/rev172_x_ttmr_mid2_loadout.json" \
  /path/to/ghl-live-r07-final-reconstruction.json "$data/rev77_miracle_loadout.json"
```

The frozen training panel generated 127 requests at 10,000 transitions, including three matching solver refusals. The full search-result digest was `eec0e755a5f68a2e065a21e22431527549049591347a89c087548452e1ab5f77`. Each library imports the same portable state into its own native allocation. The official Linux production library had SHA-256 `18fdb5a9775ac785a4ede1a56fff9903c699e8bc4902e082348915dbc96be1f1`. Compiler, target CPU and training workload affect the resulting binary.

### 可选 LLVM PGO / Optional LLVM PGO

使用与 Clang 配套的 `llvm-profdata`，可以用自己的练习题训练编译优化。建议覆盖不同偶像类型，将用于测速度的开局留出。以下命令沿用上面的 shell 变量。每次训练使用新目录。更换源码或工具链后应重新采集。

```sh
profile_dir=$(mktemp -d)
instrumented="$profile_dir/libgkmscore-s2-train.$suffix"
optimized="$libdir/libgkmscore-s2-pgo.$suffix"

python3 runtime/s2_native/build.py --engine "$GKMS_ROOT" \
  --profile-generate --output "$instrumented"
LLVM_PROFILE_FILE="$profile_dir/train-%p.profraw" \
  python3 runtime/s2_native/verify.py --library "$instrumented" "$fixture"

if [ "$(uname -s)" = Darwin ]; then
  xcrun llvm-profdata merge "$profile_dir"/*.profraw -o "$profile_dir/s2.profdata"
else
  llvm-profdata merge "$profile_dir"/*.profraw -o "$profile_dir/s2.profdata"
fi
python3 runtime/s2_native/build.py --engine "$GKMS_ROOT" \
  --profile-use "$profile_dir/s2.profdata" --output "$optimized"
python3 runtime/s2_native/verify.py --library "$optimized" --reference "$lib" "$fixture"
export GKMSCLIGPU_LIB="$optimized" UINET_NATIVE_LIB="$optimized"
```

For a representative profile, pass additional local loadout JSON files to the training invocation or run the instrumented library in your own S2 practice games. Compiler profiles carry execution frequencies and depend on the build. Training on different games can change run time. This recipe needs no hosted evaluation or publication.

The MIT license at the repository root covers this accelerator. GKMSProject source, compiled libraries, upstream game data and training profiles are supplied or built separately.
