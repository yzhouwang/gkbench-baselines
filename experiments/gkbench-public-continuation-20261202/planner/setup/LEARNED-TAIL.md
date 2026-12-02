# 学得的后备策略能否兑现准备 / Learned continuation after setup

使用先前固定的五个局面、40 个牌序和全部四组动作方案。只替换未被计划覆盖的公共策略，从旧 UINet 换成训练外新策略。配对比较使用相同牌序，每个局面等权。这是看到原版准备实验后的二次分析。

| 新后备相对旧后备 | 几何比分变化 | 双层 95% 区间 | 正／零／负 |
|---|---:|---:|---:|
| 准备后纯公共续行 | -5.66% | -13.82% 至 +3.09% | 9/18/13 |
| 直接打分后纯公共续行 | +1.99% | -4.67% 至 +12.88% | 9/18/13 |
| 纯公共续行的准备特有增益 | -7.51% | -20.37% 至 +3.99% | 15/10/15 |
| 准备后执行相同条件计划 | -4.07% | -11.55% 至 +3.56% | 8/18/14 |
| 直接打分后执行相同条件计划 | -0.75% | -6.81% 至 +4.77% | 8/22/10 |
| 带计划的准备特有增益 | -3.35% | -10.69% 至 +2.64% | 10/18/12 |

准备特有增益取相同牌序的配对对数差，即新策略给准备首步带来的对数收益减去它给打分首步带来的对数收益。因家族仅五个，区间作描述性用途。

## English

The learned policy replaces only the public fallback in the original four cells. Identical initial conditions, scoring worlds, and GNRPA-derived controls let the comparison isolate the new fallback’s terminal performance after an identical setup or direct-payoff action.

[预先界定的二次比较](tail-protocol.md) · [逐牌序](tail-scores.csv) · [统计](tail-summary.json)
