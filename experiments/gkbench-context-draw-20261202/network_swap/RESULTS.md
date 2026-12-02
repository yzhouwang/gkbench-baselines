# 只替换公开提名网络

在事先封存的 62 个公开局面中，将 UINet 2.1 的提名换成历史网络 GKMSUINet G3a，**候选集合只在 5 处变化，最后选出的根动作仅在 1 处变化**。这两个动作在该处 16 副独立后缀和原始自然后缀中均取得相同终分。其余 61 处选出的动作相同。两个提名器在这组固定测试中的配对成绩完全一致。

| 固定宽度候选与续行 | 实际变化 | 16 副独立后缀 / 局面 | 原始自然后缀 |
|---|---:|---:|---:|
| 只换 Top-k 提名，用同一批 12 副选择根招 | 成员变化 5/62，含顺序变化 12/62；根招变化 1/62 | 992 对逐一同分 | 62 对逐一同分 |
| 强制各自首选，随后同用 2.1 打到终局 | 首选变化 8/62 | +0.43% ［−1.93%，+3.80%］ | −0.23% ［−3.84%，+3.55%］ |

61 处使用两个名额，1 处使用三个。用之前保存的逐动作终分比较根招，12 个选择后缀、16 个测试后缀及自然后缀完全固定，收益同分时依各网络的原排序选定。局面均来自公开山札最多剩一张、至少三个合法动作的范围。唯一改变最终根招的情况为 AS-C5BZYMZR，手牌下标 2、3 对应两张不同的实体卡。这个面板不能排除其他类型的局面出现收益差。[逐局面更换的候选与实际招数](menu-rows.json) · [配对结果](menu-summary.json) · [唯一改变的根招](changed-action.json)

## 两个网络各自打完整局

在另一个相同的 186 副自然开局测试中，两网各自每一步只取公开概率最高的合法动作。G3a 对 UINet 2.1 共 **81 胜、34 平、71 负**。按网站正分几何口径为 **−0.88%**，95% 区间 **−6.05% 至 +4.65%**，包含 185 对正分。在偶像之路 AS-VDRGQ3P2 的一局 G3a 取得 0，UINet 2.1 为 257,338，FanBudget 为 579,661。使用 `log(1+终分)` 保留全部 186 副时，G3a 相对 2.1 为 **−6.54%**［−24.21%，+3.79%］。

| 集合 | 自然开局 | 正分对数 | G3a 相对 2.1 的几何变化 | 95% 区间 |
|---|---:|---:|---:|---:|
| 初 | 18 | 18 | −0.62% | −13.71% 至 +17.19% |
| HIF | 42 | 42 | −5.47% | −16.06% 至 +4.84% |
| NIA | 42 | 42 | −1.02% | −8.25% 至 +5.58% |
| 偶像之路 | 42 | 41 | −3.40% | −17.49% 至 +11.50% |
| 个人集合 | 42 | 42 | +6.50% | −3.29% 至 +18.16% |

每个集合与集合内题族等权，95% 区间在各集合内重抽题族，再抽家族内配对牌序，重复 20,000 次。两个网络的所有实际合法动作和终分都由原版 rules 67 重放，G3a 的 5,179 步均用官方全输出接口重新选招。UINet 2.1 的对照共 5,184 步。G3a 单独出牌相对完整 FanBudget 的正分几何变化为 −16.62%［−24.23%，−8.40%］。[逐局原始分](scores.csv) · [计分与零分敏感性](scores.json) · [独立原版重放](greedy-verified.json)

## 模型、输入与速度

G3a 的 ONNX 文件 SHA-256 为 `56215209446820d5898c8fe9e009960d22403102620711104cf276738f5d2351`。模型使用包括 `t_rel` 在内的公开 UIObs v2 输入，元数据没有 horizon 标志。所用引擎中的官方推理、编码、特征、输入规格、观测等 8 份源码与该 ONNX 随附的相应文件逐文一致。整个 G3a 试验仅使用这份独立公开网络、原版矩阵编码与 CPU 推理。在 62 个固定局面，简化的 logits-only 接口和官方完整输出的每个合法动作概率差都为零。将生产版 UINet 2.1 编码也单独复算，这 62 处两种编码器输出的全部张量均逐元素相同。同一输入加到两个不同权重时，15 处的完整排序发生变化。[原始模型接口与校验和](encoder-parity.json) · [相同张量对照](same-input.json)

两个网络单线程、在同一台 Mac 上完成 186 局独立贪心。G3a 约 42.07 个决策进程 CPU 秒（每局 0.226 秒），2.1 约 150.47 秒（每局 0.809 秒）。两个整局批次在不同时段执行，也使用了各自的公开编码实现。另在 62 个固定局面轮换先后顺序，冻结同一份逐元素相同的输入张量，分别运行单线程 ONNX logits：G3a 共用 341.99 CPU 毫秒，2.1 用 1,009.79 CPU 毫秒。G3a 在该测试上约为 2.1 的 **2.95 倍推理速度**。独立计时的公开编码则分别是 130.93 和 67.45 CPU 毫秒。整套 FanBudget 更换提名器的时间与成绩仍需该整局组合自身的对照。[同输入交错计时](matched-timing.json)

## English

Replacing only UINet 2.1's candidates with the historical public G3a network changed the shortlisted set on 5 of 62 fixed late-pile states. The resulting selected action changed once. All 992 independent held-out suffixes and all 62 original suffixes tied under the same 2.1 continuation. G3a and 2.1 had identical input tensors on every inspected public state. In independent greedy play on 186 fresh deals, G3a achieved −0.88% relative geometric terminal score on 185 positive pairs (95% interval −6.05% to +4.65%). G3a scored zero once. With log1p retaining that deal, the change was −6.54% (−24.21% to +3.79%). ONNX inference alone was 2.95 times faster on the identical-tensor timing panel. All results are local practice data.
