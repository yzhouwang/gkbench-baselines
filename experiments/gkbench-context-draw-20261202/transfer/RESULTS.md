# UINet 的便宜续行能替代多少强玩家标签

目标是 FanBudget 打完后，同一张公开画面里先抽 A 相对先抽 B 的实际终分差。八个题族各一个新局面，每处八个配对后缀。先拿其中七个后缀估计第八个的分差，再轮换留出的后缀。各局面的分差除以换牌前的公开分数尺度，按题族等权计算均方误差。

用同屏其余七副 UINet 分差预测留出的 FanBudget 分差，均方误差为 0.2568，用七副 FanBudget 自身分差为 0.3104，直接预测零为 0.3005。两种七副估计的差异很不确定，使用 FanBudget 标签的误差降低量为 −0.0536，整题族重抽的 95% 区间为［−0.1353，+0.0050］。一个较强的续行策略可以带来更高终分，但如果每个局面只测少数后缀，很难得出稳定的单卡价差。[逐族留一计算](scores.json)

另封存同一批八个局面，增加 **320 对**独立的便宜 UINet 换牌续行。对比生产一处标签的两种预算。参照直接取七对 FanBudget 分差均值，混合方法使用六对 FanBudget、同六对 UINet，以及四十对新的 UINet。用另七个家族估计校正系数。混合方法在现有校准数据下少用 **2.62%** 的决策 CPU，原校准面板另计 3,094 CPU 秒。640 条新增便宜续行均经原版裁判重放。[新增换牌后缀及成本](../tail/cheap40/README.md)

| 估计量 | 预测留出 FanBudget 分差的均方误差 |
|---|---:|
| 七副 FanBudget 的均值 | 0.31041 |
| 六副 FanBudget 的均值 | 0.31668 |
| 四十副独立 UINet 的均值 | 0.31882 |
| 预定的非负系数混合估计 | 0.31668 |

混合估计在六副强玩家均值上，加上“独立 UINet 均值减同六副配对 UINet 均值”乘以系数。八次留一题族校准都得到负的原始系数，按事先的非负限制取零；相对七副强玩家，配对均方误差增加 0.00626。在一次事后敏感性核查中，允许系数通过零变为负数，误差降到 0.29972，相对参照的降低量为 0.01069［−0.01081，+0.04159］。这个额外对照只支持在更多独立局面上重测有符号校正，暂时没有据此训练新玩家。[预定方案](hybrid.md) · [成本与误差](hybrid.json) · [有符号校正敏感性](signed-sensitivity.json)

## English

The target is a paired draw contrast under search, rather than the search player's absolute return. With only eight repeated expensive suffixes per screen, seven search labels did not provide demonstrably better predictive accuracy than seven greedy labels. A comparable-cost control-variate pilot used six paired expensive/cheap labels plus forty independent cheap labels. Its prespecified nonnegative correction had zero fitted weight in each leave-one-family-out calibration. An exploratory signed correction reduced squared error from 0.31041 to 0.29972 with an interval spanning no gain. The study measures label precision on eight fixed screens, with no deployment score attached.
