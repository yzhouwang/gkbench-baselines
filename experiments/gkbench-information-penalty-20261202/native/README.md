# 原生重洗抽牌罚项 / Native recycle-draw penalty

同一个 rules 67 动态库承担对照与实验。候选第一步发生的重洗抽牌也会计入。每条 GNRPA 路线按原始终局分减去累计罚项进行比较，包括贪心起点、各层精英、策略适配的目标路线和提前停止用的小型精确搜索。原始终分、校正值、首步及全路线有效抽牌次数分别返回。实现保留单次搜索的前缀缓存，缓存终点和检查点一并保留罚项。每个并发工作线程有独立的权重指针，模拟副本独立记录累计值。[库的构建](build.py) · [公共权重接口](penalty_native.py)

罚项只在旧牌堆用完、弃牌区整堆重洗、随后立即固定抽取其中部分牌时生效。设弃牌区有 N 张，需抽 k 张，每张牌的公开权重为 w。一次创新量为：

`root_scale × (抽中 k 张牌的权重之和 − k/N × 全部 N 张牌的权重之和)`

同名牌按张数计算，用抽前的卡名及升级状态查表。发牌附带的支援升级和移动触发发生在取样之后。整堆抽空不产生罚项。未知有序旧牌堆、后续普通抽牌及 Synchro 合牌不会触发这一版罚项。[原生实现](draw.h) · [冻结卡牌估值](../value/card_value.py)

在可交换的重洗模型中，每张牌的边缘入选概率为 k/N，因此任意预先选定的公开打法的平均费用为零。官方引擎用单个 xorshift32 状态实现 Fisher–Yates，给定任意完整公开历史后的分布与理想洗牌可能有差异。原版洗牌函数在七种实际尺寸上各取 65,536 个独立均匀非零种子，总计 458,752 次。各尺寸的抽牌费用平均值绝对值至多为同一尺寸抽牌费用标准差的 0.0056；各牌入选频率相对 k/N 的最大绝对偏差为 0.0049。这项抽样检查只针对独立起始 RNG 的机制。[洗牌检查](shuffle-check.json)

另在 10 个以往的开发局面各抽三个新模拟世界，对全部合法动作做 2,000 扩展的启用／关闭对照。150 个候选都重新执行了关闭罚项的胜出路线和启用后的胜出路线，逐项重建两者原分及罚分。150 个启用候选的原分、罚项和有效抽牌次数均可复现，45 个候选的强制首步已触发罚项。新旧胜出路线有 90 个不同。与关罚胜者事后补算的校正值相比，启用罚项后的搜索在 44 个候选上更高，在 42 个上更低，其余相同。有限预算和路线适配会改变实际探索的分支。这个结果衡量搜索内部动作，不作为实战涨分。[逐候选结果](route-audit.json) · [审计脚本](audit_routes.py) · [独立零罚项兼容性核对](../bench/parity-audit.json)

## Build and replay

```bash
python3 native/build.py /path/to/pinned/GKMSProject
bash bench/operator_env.sh ../native/audit_routes.py
```

Run the commands from the study directory. Load the resulting library in both the SDK and UINet before initializing either package. The Mac artifact is `libgkmscore-info.dylib`; the Linux build uses `libgkmscore-info.so`. The builder reads the adjacent frozen exact-prefix implementation and copies engine headers into a temporary directory. A stock-rules referee can replay the moves because the scoring change affects the search objective only. Cases with engine refusals return their native status to the caller.

The penalty is the value surprise in the first fixed batch after an actual full graveyard recycle. GNRPA maximizes the penalized reward internally at each level. The root is forced on the same metered native clone used to start the search, including terminal roots. Raw points and the selected path remain available for independent replay. Exact centering holds for an exchangeable shuffle model with fixed public card weights.
